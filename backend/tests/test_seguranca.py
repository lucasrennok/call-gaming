"""Testes das proteções da API local (rodam no CI e no workflow de segurança)."""

import pytest
from fastapi.testclient import TestClient

from callgaming.api import criar_app

pytestmark = pytest.mark.seguranca

ROTAS = [
    ("get", "/api/config"),
    ("put", "/api/config"),
    ("put", "/api/segredos"),
    ("post", "/api/enviar"),
    ("post", "/api/jogar"),
    ("post", "/api/login"),
    ("post", "/api/testar/discord"),
    ("post", "/api/testar/email"),
    ("post", "/api/dados/apagar"),
    ("post", "/api/desinstalar"),
    ("post", "/api/desligar"),
]


@pytest.mark.parametrize("metodo,rota", ROTAS)
def test_rotas_exigem_token(cru, metodo, rota, falsos):
    r = getattr(cru, metodo)(rota, **({"json": {}} if metodo != "get" else {}))
    assert r.status_code == 403
    assert falsos.envios == [] and falsos.jogos == [] and falsos.logins == 0


@pytest.mark.parametrize("metodo,rota", ROTAS)
def test_token_errado(cru, metodo, rota):
    r = getattr(cru, metodo)(rota, headers={"X-Token": "chute"})
    assert r.status_code == 403


@pytest.mark.parametrize("host", ["evil.com", "evil.com:8765", "127.0.0.1:9999", "0.0.0.0:8765", ""])
def test_bloqueia_dns_rebinding(cliente, host):
    r = cliente.get("/api/sessao", headers={"Host": host})
    assert r.status_code == 403
    r = cliente.get("/api/config", headers={"Host": host})
    assert r.status_code == 403


@pytest.mark.parametrize("origem", ["https://evil.com", "http://localhost:3000", "null"])
def test_bloqueia_outra_origem(cliente, origem, falsos):
    r = cliente.post("/api/enviar", headers={"Origin": origem})
    assert r.status_code == 403
    assert falsos.envios == []


def test_aceita_propria_origem(cliente):
    r = cliente.get("/api/config", headers={"Origin": "http://127.0.0.1:8765"})
    assert r.status_code == 200


def test_aceita_origin_null_da_propria_pagina(cliente, falsos):
    """Firefox manda Origin: null em POST/PUT da própria página em alguns casos."""
    r = cliente.post("/api/enviar", headers={"Origin": "null", "Sec-Fetch-Site": "same-origin"})
    assert r.status_code == 200
    assert len(falsos.envios) == 1


@pytest.mark.parametrize("site", ["cross-site", "same-site", "none", None])
def test_origin_null_sem_confirmacao_do_navegador_e_recusado(cliente, falsos, site):
    cab = {"Origin": "null"}
    if site:
        cab["Sec-Fetch-Site"] = site
    assert cliente.post("/api/enviar", headers=cab).status_code == 403
    assert falsos.envios == []


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
def test_recusa_pedido_de_outro_site_mesmo_sem_origin(cliente, falsos, site):
    assert cliente.post("/api/enviar", headers={"Sec-Fetch-Site": site}).status_code == 403
    assert falsos.envios == []


def test_referrer_policy_nao_faz_navegador_mandar_null(cliente):
    assert cliente.get("/api/config").headers["referrer-policy"] == "same-origin"


def test_sem_cors(cliente):
    r = cliente.options("/api/config", headers={
        "Origin": "https://evil.com", "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "x-token"})
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_token_muda_a_cada_execucao(armazem):
    a = criar_app(armazem, web=False).state.token
    b = criar_app(armazem, web=False).state.token
    assert a != b and len(a) >= 32


def test_segredos_nunca_voltam_pro_navegador(cliente):
    token_bot, senha = "MTIz.SEGREDO-DO-BOT.xyz", "senhadeappsecreta"
    r = cliente.put("/api/segredos", json={"discord_bot_token": token_bot, "smtp_senha": senha})
    for resposta in (r, cliente.get("/api/config"), cliente.put("/api/config", json={})):
        assert token_bot not in resposta.text
        assert senha not in resposta.text


def test_segredos_nao_vao_pro_config_json(cliente, armazem):
    cliente.put("/api/segredos", json={"discord_bot_token": "SEGREDO123"})
    cliente.put("/api/config", json={"jogo": "x"})
    assert "SEGREDO123" not in armazem.arq_config.read_text(encoding="utf-8")
    assert "SEGREDO123" in armazem.arq_env.read_text(encoding="utf-8")


@pytest.mark.parametrize("valor", ["linha1\nX=injetado", "a\rb", "a\x00b"])
def test_segredo_nao_injeta_linha_no_env(cliente, armazem, valor):
    r = cliente.put("/api/segredos", json={"discord_bot_token": valor})
    assert r.status_code == 422
    assert "injetado" not in (armazem.arq_env.read_text() if armazem.arq_env.exists() else "")


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/api/config")
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"


def test_sem_docs_publicas(cliente):
    for rota in ("/docs", "/redoc", "/openapi.json"):
        assert cliente.get(rota).status_code == 404


def test_estaticos_nao_saem_da_pasta(tmp_path, armazem):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<html>INDEX</html>")
    (tmp_path / "segredo.txt").write_text("NAO-PODE-VAZAR")
    c = TestClient(criar_app(armazem, web=web), base_url="http://127.0.0.1:8765")
    for rota in ("/../segredo.txt", "/%2e%2e/segredo.txt", "/..%2fsegredo.txt"):
        assert "NAO-PODE-VAZAR" not in c.get(rota).text
    assert "INDEX" in c.get("/qualquer/rota").text


def test_modo_dev_libera_vite(monkeypatch, armazem):
    monkeypatch.setenv("CALLGAMING_DEV", "1")
    c = TestClient(criar_app(armazem, web=False), base_url="http://localhost:5173")
    assert c.get("/api/sessao").status_code == 200


def test_servidor_so_escuta_localhost():
    import inspect

    from callgaming import app
    assert 'host="127.0.0.1"' in inspect.getsource(app.main)
