from callgaming.config import SEGREDO_DISCORD, SEGREDO_SMTP
from callgaming.jogo import ErroJogo


def test_config_inicial(cliente):
    r = cliente.get("/api/config")
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["config"]["plataformas"]["discord"] is True
    assert corpo["segredos"] == {"discord_bot_token": False, "smtp_senha": False}


def test_salvar_config(cliente, armazem):
    cfg = cliente.get("/api/config").json()["config"]
    cfg["jogo"] = "C:/Riot Games/Riot Client"
    cfg["contatos"] = [{"nome": "Amigo", "whatsapp": "+55 19 99999-9999"}]
    r = cliente.put("/api/config", json=cfg)
    assert r.status_code == 200
    assert r.json()["config"]["contatos"][0]["whatsapp"] == "5519999999999"
    assert armazem.carregar().jogo == "C:/Riot Games/Riot Client"


def test_salvar_config_invalida_retorna_422(cliente):
    r = cliente.put("/api/config", json={"contatos": [{"discord_id": "abc"}]})
    assert r.status_code == 422


def test_segredos_manter_trocar_apagar(cliente, armazem):
    cliente.put("/api/segredos", json={"discord_bot_token": "T1", "smtp_senha": "abcd efgh ijkl mnop"})
    assert armazem.segredos() == {SEGREDO_DISCORD: "T1", SEGREDO_SMTP: "abcdefghijklmnop"}

    r = cliente.put("/api/segredos", json={"smtp_senha": None})  # None = manter
    assert r.json()["segredos"] == {"discord_bot_token": True, "smtp_senha": True}

    cliente.put("/api/segredos", json={"discord_bot_token": ""})  # vazio = apagar
    assert armazem.segredos()[SEGREDO_DISCORD] == ""
    assert armazem.segredos()[SEGREDO_SMTP] == "abcdefghijklmnop"


def test_enviar(cliente, falsos):
    r = cliente.post("/api/enviar")
    assert r.status_code == 200
    assert r.json()["resultados"][0]["ok"] is True
    assert len(falsos.envios) == 1


def test_jogar_chamando(cliente, falsos, armazem):
    cfg = armazem.carregar()
    cfg.jogo = "steam://rungameid/1"
    armazem.salvar(cfg)
    r = cliente.post("/api/jogar", json={"chamar": True}).json()
    assert r["jogo"]["ok"] is True
    assert falsos.jogos == [("steam://rungameid/1", "")]
    assert len(falsos.envios) == 1


def test_so_jogar_nao_envia(cliente, falsos):
    r = cliente.post("/api/jogar", json={"chamar": False}).json()
    assert r["resultados"] == []
    assert falsos.envios == []


def test_jogo_com_erro_ainda_chama(cliente, falsos):
    falsos.erro_jogo = ErroJogo("configure o jogo")
    r = cliente.post("/api/jogar", json={"chamar": True}).json()
    assert r["jogo"] == {"ok": False, "erro": "configure o jogo"}
    assert len(falsos.envios) == 1


def test_login_so_uma_janela(cliente):
    assert cliente.post("/api/login").status_code == 200
    assert cliente.post("/api/login").status_code == 409


def test_desligar_chama_callback(cliente, app):
    chamado = []
    app.state.desligar = lambda: chamado.append(1)
    assert cliente.post("/api/desligar").status_code == 200
    assert chamado == [1]
