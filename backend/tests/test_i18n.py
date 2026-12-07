"""Mensagens do backend em português e inglês."""

import pytest

from callgaming import i18n
from callgaming.config import Config, Contato
from callgaming.envios import formatar, sorteia


@pytest.mark.parametrize("cabecalho,esperado", [
    ("en", "en"), ("en-US,en;q=0.9", "en"), ("pt-BR", "pt"), ("es", "pt"), ("", "pt"), (None, "pt"),
])
def test_normalizar(cabecalho, esperado):
    assert i18n.normalizar(cabecalho) == esperado


def test_todas_as_chaves_existem_nos_dois_idiomas():
    assert set(i18n.TEXTOS["pt"]) == set(i18n.TEXTOS["en"])
    assert set(i18n.MENSAGENS_PADRAO) == set(i18n.ASSUNTO_PADRAO) == set(i18n.IDIOMAS)


def test_t_usa_o_idioma_do_pedido():
    token = i18n.idioma_atual.set("en")
    try:
        assert i18n.t("v_email") == "invalid email"
        assert i18n.t("v_email", "pt") == "email inválido"
    finally:
        i18n.idioma_atual.reset(token)
    assert i18n.t("v_email") == "email inválido"


def test_valor_do_usuario_nao_vira_formatacao():
    assert i18n.t("jogo_nao_achei", "en", arquivo="{0.__class__}") == "couldn't find the file {0.__class__}"


def test_validacao_em_ingles(cliente):
    r = cliente.put("/api/config", json={"contatos": [{}, {"whatsapp": "123"}]},
                    headers={"Accept-Language": "en"})
    assert r.status_code == 422
    assert r.json()["erro"].startswith("contact 2: WhatsApp: use country code")


def test_validacao_em_portugues_por_padrao(cliente):
    r = cliente.put("/api/config", json={"mensagens": ["x" * 501]})
    assert r.json()["erro"] == "cada mensagem pode ter no máximo 500 caracteres"


def test_erros_genericos_do_pydantic_traduzidos(cliente):
    r = cliente.put("/api/config", json={"intervalo_envio": 99, "jogo_nome": "x" * 61},
                    headers={"Accept-Language": "en"})
    assert "must be at most 30" in r.json()["erro"]
    assert "at most 60 characters" in r.json()["erro"]


def test_erro_de_validacao_nao_devolve_o_valor_enviado(cliente):
    """O padrão do FastAPI ecoa o 'input'; aqui um token com quebra de linha vazaria."""
    r = cliente.put("/api/segredos", json={"discord_bot_token": ["TOKEN-SECRETO"]})
    assert r.status_code == 422
    assert "TOKEN-SECRETO" not in r.text


def test_erro_de_envio_em_ingles(armazem):
    from fastapi.testclient import TestClient

    from callgaming.api import criar_app
    c = TestClient(criar_app(armazem, web=False), base_url="http://127.0.0.1:8765")
    c.headers["X-Token"] = c.get("/api/sessao").json()["token"]
    r = c.post("/api/testar/discord", headers={"Accept-Language": "en"})
    assert r.json() == {"ok": False, "erro": "bot token not set"}
    r = c.post("/api/testar/discord")
    assert r.json() == {"ok": False, "erro": "token do bot não configurado"}


def test_erros_de_protecao_em_ingles(cru):
    assert cru.get("/api/config", headers={"Accept-Language": "en"}).json() == {
        "erro": "invalid session, please reload the page"}


# ------------------------------------------------ idioma salvo e padrões

def test_idioma_invalido():
    with pytest.raises(ValueError):
        Config(idioma="fr")


def test_trocar_idioma_troca_mensagens_padrao(cliente, armazem):
    cfg = cliente.get("/api/config").json()["config"]
    assert cfg["idioma"] == "" and cfg["mensagens"][0] == "Vou jogar agora, bora?"
    cfg["idioma"] = "en"
    cfg = cliente.put("/api/config", json=cfg).json()["config"]
    assert cfg["mensagens"] == list(i18n.MENSAGENS_PADRAO["en"])
    assert cfg["email"]["assunto"] == "Wanna play?"
    cfg["idioma"] = "pt"
    cfg = cliente.put("/api/config", json=cfg).json()["config"]
    assert cfg["mensagens"][0] == "Vou jogar agora, bora?"


def test_trocar_idioma_mantem_mensagens_da_pessoa(cliente):
    cfg = cliente.get("/api/config").json()["config"]
    cfg["mensagens"] = ["minha mensagem"]
    cfg["email"]["assunto"] = "meu assunto"
    cfg = cliente.put("/api/config", json=cfg).json()["config"]
    cfg["idioma"] = "en"
    cfg = cliente.put("/api/config", json=cfg).json()["config"]
    assert cfg["mensagens"] == ["minha mensagem"]
    assert cfg["email"]["assunto"] == "meu assunto"


def test_variavel_jogo_sem_nome_no_idioma_do_app():
    assert formatar("I'll play {jogo}", Config(idioma="en")) == "I'll play the game"
    assert formatar("vou jogar {jogo}", Config(idioma="pt")) == "vou jogar o jogo"


def test_sorteia_sem_mensagens_usa_padrao_do_idioma():
    assert sorteia(Config(idioma="en", mensagens=[]), Contato()) == "Wanna play?"
