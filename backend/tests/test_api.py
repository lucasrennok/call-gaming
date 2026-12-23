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
    assert r["jogo"] == {"ok": False, "erro": "configure o jogo", "ja_aberto": False}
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


def test_testar_nao_mostra_erro_inesperado(armazem, falsos):
    from fastapi.testclient import TestClient

    from callgaming.api import criar_app

    def quebra(*_):
        raise ValueError("detalhe interno C:/caminho/secreto")

    app = criar_app(armazem, web=False, testar_bot=quebra, testar_smtp=quebra, enviar=falsos.enviar)
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    c.headers["X-Token"] = c.get("/api/sessao").json()["token"]
    for rota in ("/api/testar/discord", "/api/testar/email"):
        resposta = c.post(rota).json()
        assert resposta["ok"] is False
        assert "secreto" not in resposta["erro"]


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
    assert armazem.carregar().jogos_detectados_origens == falsos.origens
    assert [j.nome for j in armazem.carregar().jogos_detectados] == ["CS2"]


# ------------------------------------------------------- automações

def test_jogo_ja_aberto_nao_abre_de_novo_mas_chama(cliente, falsos):
    cfg = cliente.get("/api/config").json()["config"]
    cfg["jogo"] = "C:/Jogos/Jogo.exe"
    cliente.put("/api/config", json=cfg)
    falsos.abertos.add("C:/Jogos/Jogo.exe")
    r = cliente.post("/api/jogar", json={"chamar": True}).json()
    assert r["jogo"] == {"ok": True, "erro": "", "ja_aberto": True}
    assert falsos.jogos == [] and len(falsos.envios) == 1


def test_jogo_aberto_pela_pasta_da_busca(cliente, falsos):
    from callgaming.detectar import JogoEncontrado

    falsos.detectados = [JogoEncontrado("CS2", "steam://rungameid/730", "", "steam", "D:/Steam/common/CS2")]
    cfg = cliente.post("/api/jogos/detectar").json()["config"]
    cfg["jogo"] = "steam://rungameid/730"
    cliente.put("/api/config", json=cfg)
    falsos.abertos.add("D:/Steam/common/CS2")
    assert cliente.post("/api/jogar", json={"chamar": False}).json()["jogo"]["ja_aberto"] is True


def test_config_mostra_jogos_sumidos(cliente, falsos):
    from callgaming.detectar import JogoEncontrado

    falsos.detectados = [JogoEncontrado("CS2", "steam://rungameid/730", "", "steam")]
    cfg = cliente.post("/api/jogos/detectar").json()["config"]
    cfg["jogo"], cfg["jogos_recentes"] = "steam://rungameid/730", [{"caminho": "steam://rungameid/570"}]
    info = cliente.put("/api/config", json=cfg).json()["info"]
    assert info["jogos_sumidos"] == ["steam://rungameid/570|"]


def test_iniciar_com_windows_segue_a_opcao(cliente, falsos, monkeypatch):
    from pathlib import Path

    monkeypatch.setattr("callgaming.sistema.suporta_inicio", lambda exe: exe is not None)
    falsos.exe = Path("C:/Jogos/callGaming.exe")
    cfg = cliente.get("/api/config").json()
    assert cfg["info"]["suporta_inicio"] is True and cfg["info"]["inicio_windows"] is False
    cfg["config"]["iniciar_com_windows"] = True
    d = cliente.put("/api/config", json=cfg["config"]).json()
    assert d["info"]["inicio_windows"] is True
    assert falsos.registro["callGaming"].endswith("--sem-navegador")
    cfg = d["config"]
    cfg["iniciar_com_windows"] = False
    assert cliente.put("/api/config", json=cfg).json()["info"]["inicio_windows"] is False
    assert "callGaming" not in falsos.registro


def test_ao_abrir_corrige_o_registro(app, falsos, armazem, monkeypatch):
    from pathlib import Path

    monkeypatch.setattr("callgaming.sistema.suporta_inicio", lambda exe: exe is not None)
    falsos.exe = Path("C:/Jogos/callGaming.exe")
    falsos.registro["callGaming"] = '"C:/velho/callGaming.exe" --sem-navegador'  # opção desligada
    app.state.ao_iniciar()
    assert "callGaming" not in falsos.registro


def test_rodando_como_codigo_nao_mexe_no_registro(cliente, falsos):
    cfg = cliente.get("/api/config").json()
    assert cfg["info"]["suporta_inicio"] is False
    cfg["config"]["iniciar_com_windows"] = True
    cliente.put("/api/config", json=cfg["config"])
    assert falsos.registro == {}


def test_atalho_so_no_exe(cliente, falsos, monkeypatch):
    from pathlib import Path

    assert cliente.post("/api/atalho").status_code == 409
    monkeypatch.setattr("callgaming.sistema.suporta_inicio", lambda exe: exe is not None)
    falsos.exe = Path("C:/Jogos/callGaming.exe")
    r = cliente.post("/api/atalho").json()
    assert r["ok"] is True and falsos.atalhos == [falsos.exe]


def test_verificacao_usa_cache_e_forca(cliente, falsos):
    cfg = cliente.get("/api/config").json()["config"]
    cfg["plataformas"]["discord"] = True
    cliente.put("/api/config", json=cfg)
    cliente.put("/api/segredos", json={"discord_bot_token": "abc"})
    falsos.bot_ok = False
    r = cliente.get("/api/verificacao").json()
    assert ("discord", "token_recusado") in {(p["area"], p["codigo"]) for p in r["problemas"]}
    falsos.bot_ok = True
    assert cliente.get("/api/verificacao").json() == r  # nada mudou: usa a última
    r2 = cliente.post("/api/verificacao", json={"forcar": True}).json()
    assert ("discord", "token_recusado") not in {(p["area"], p["codigo"]) for p in r2["problemas"]}


def test_versao_nova_aparece_no_info(app, cliente, falsos):
    url = "https://github.com/lucasrennok/call-gaming/releases/tag/v9.0.0"
    falsos.versao_github = {"disponivel": True, "versao": "9.0.0", "url": url}
    app.state.ao_iniciar()
    assert cliente.get("/api/config").json()["info"]["atualizacao"]["url"] == url


def test_sem_aviso_de_versao_quando_desligado(app, cliente, falsos, armazem):
    cfg = armazem.carregar().model_copy(update={"verificar_atualizacoes": False})
    armazem.salvar(cfg)
    falsos.versao_github = {"disponivel": True, "versao": "9.0.0", "url": "x"}
    app.state.ao_iniciar()
    assert cliente.get("/api/config").json()["info"]["atualizacao"] is None


def test_desinstalar_tira_do_iniciar_com_windows(armazem, falsos, monkeypatch):
    from pathlib import Path

    from conftest import RegistroFalso
    from fastapi.testclient import TestClient

    from callgaming.api import criar_app

    monkeypatch.setattr("callgaming.sistema.suporta_inicio", lambda exe: exe is not None)
    falsos.registro["callGaming"] = '"C:/Jogos/callGaming.exe" --sem-navegador'
    app = criar_app(armazem, web=False, desinstalar=lambda apagar: None, eh_executavel=lambda: True,
                    caminho_exe=lambda: Path("C:/Jogos/callGaming.exe"),
                    registro_inicio=RegistroFalso(falsos),
                    desligar_depois=lambda d: None)
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    c.headers["X-Token"] = c.get("/api/sessao").json()["token"]
    assert c.post("/api/desinstalar", json={"confirmar": True}).status_code == 200
    assert falsos.registro == {}
