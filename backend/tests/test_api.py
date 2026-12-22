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


def test_salvar_lembra_jogos_recentes(cliente):
    cfg = cliente.get("/api/config").json()["config"]
    for caminho in ("C:/a.exe", "C:/b.exe", "C:/a.exe"):
        cfg["jogo"] = caminho
        cfg = cliente.put("/api/config", json=cfg).json()["config"]
    assert [j["caminho"] for j in cfg["jogos_recentes"]] == ["C:/a.exe", "C:/b.exe"]


def test_esquecer_jogo_recente(cliente):
    cfg = cliente.get("/api/config").json()["config"]
    cfg["jogo"], cfg["jogos_recentes"] = "C:/a.exe", [{"caminho": "C:/b.exe"}]
    cfg = cliente.put("/api/config", json=cfg).json()["config"]
    cfg["jogos_recentes"] = [j for j in cfg["jogos_recentes"] if j["caminho"] != "C:/b.exe"]
    cfg = cliente.put("/api/config", json=cfg).json()["config"]
    assert [j["caminho"] for j in cfg["jogos_recentes"]] == ["C:/a.exe"]


def test_info_mostra_sessao_do_navegador(cliente):
    assert cliente.get("/api/config").json()["info"]["sessao_navegador"] is False


def test_testar_discord_e_email(armazem, falsos):
    from fastapi.testclient import TestClient

    from callgaming.api import criar_app

    def bot(token):
        if token != "BOM":
            raise RuntimeError("token do bot inválido")
        return "MeuBot"

    app = criar_app(armazem, web=False, testar_bot=bot, testar_smtp=lambda cfg, s: None,
                    enviar=falsos.enviar)
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    c.headers["X-Token"] = c.get("/api/sessao").json()["token"]
    assert c.post("/api/testar/discord").json() == {"ok": False, "erro": "token do bot inválido"}
    c.put("/api/segredos", json={"discord_bot_token": "BOM"})
    assert c.post("/api/testar/discord").json() == {"ok": True, "bot": "MeuBot"}
    assert c.post("/api/testar/email").json() == {"ok": True}


def test_javascript_com_tipo_certo_mesmo_com_registro_do_windows_errado(tmp_path, armazem):
    """No Windows o registro pode dizer que .js é text/plain; com nosniff a página quebra."""
    import mimetypes

    from fastapi.testclient import TestClient

    from callgaming.api import criar_app

    web = tmp_path / "web"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<html></html>")
    (web / "assets" / "index.js").write_text("console.log(1)")
    (web / "assets" / "index.css").write_text("body{}")
    mimetypes.add_type("text/plain", ".js")  # simula o registro errado
    mimetypes.add_type("text/plain", ".css")

    c = TestClient(criar_app(armazem, web=web), base_url="http://127.0.0.1:8765")
    assert c.get("/assets/index.js").headers["content-type"].startswith("text/javascript")
    assert c.get("/assets/index.css").headers["content-type"].startswith("text/css")
    assert c.get("/").headers["content-type"].startswith("text/html")


# ------------------------------------------------------- jogos detectados

def test_procurar_jogos_salva_no_config(cliente, falsos):
    from callgaming.detectar import JogoEncontrado

    falsos.detectados = [
        JogoEncontrado("VALORANT", "C:/Riot/RiotClientServices.exe",
                       "--launch-product=valorant --launch-patchline=live", "riot"),
        JogoEncontrado("CS2", "steam://rungameid/730", "", "steam"),
    ]
    r = cliente.post("/api/jogos/detectar")
    assert r.status_code == 200
    cfg = r.json()["config"]
    assert [j["nome"] for j in cfg["jogos_detectados"]] == ["VALORANT", "CS2"]
    assert cfg["jogos_detectados"][0]["origem"] == "riot"
    assert cfg["jogos_detectados_em"]


def test_painel_nao_sobrescreve_jogos_detectados(cliente, falsos):
    from callgaming.detectar import JogoEncontrado

    falsos.detectados = [JogoEncontrado("CS2", "steam://rungameid/730", "", "steam")]
    cfg = cliente.post("/api/jogos/detectar").json()["config"]
    cfg["jogos_detectados"] = [{"nome": "Falso", "caminho": "C:/virus.exe", "origem": "gog"}]
    cfg = cliente.put("/api/config", json=cfg).json()["config"]
    assert [j["nome"] for j in cfg["jogos_detectados"]] == ["CS2"]


def test_mesmo_lancador_com_args_diferentes_sao_recentes_diferentes(cliente):
    cfg = cliente.get("/api/config").json()["config"]
    exe = "C:/Riot/RiotClientServices.exe"
    for produto in ("valorant", "league_of_legends"):
        cfg["jogo"], cfg["jogo_args"] = exe, f"--launch-product={produto}"
        cfg = cliente.put("/api/config", json=cfg).json()["config"]
    assert [j["args"] for j in cfg["jogos_recentes"]] == [
        "--launch-product=league_of_legends", "--launch-product=valorant"]


def test_estado_inicial_atualiza_jogos(app, falsos, armazem):
    from callgaming.detectar import JogoEncontrado

    falsos.detectados = [JogoEncontrado("CS2", "steam://rungameid/730", "", "steam")]
    assert app.state.atualizar_jogos() is True
    assert [j.nome for j in armazem.carregar().jogos_detectados] == ["CS2"]
