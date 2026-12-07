import io
import json
import smtplib
import urllib.error

import pytest

from callgaming import envios
from callgaming.config import SEGREDO_DISCORD, SEGREDO_SMTP, Config, Contato, EmailCfg


def cfg_com(**kw) -> Config:
    base = dict(
        mensagens=["bora"],
        contatos=[
            Contato(nome="Amigo", discord_id="123456789012345678", email="amigo@x.com"),
            Contato(nome="Desligado", ativo=False, discord_id="223456789012345678", email="d@x.com"),
            Contato(nome="SoZap", whatsapp="5519999999999"),
        ],
        email=EmailCfg(usuario="eu@x.com", remetente_nome="Jogador", assunto="Bora?"),
    )
    base.update(kw)
    return Config(**base)


def test_destinos_pula_inativos_e_vazios():
    cfg = cfg_com()
    assert [c.nome for c in envios.destinos(cfg, "discord")] == ["Amigo"]
    assert [c.nome for c in envios.destinos(cfg, "whatsapp")] == ["SoZap"]


def test_sorteia_sem_mensagens():
    assert envios.sorteia(Config(mensagens=[])) == "Bora jogar?"


# ---------------------------------------------------------------- Discord

class RespostaFalsa(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def urlopen_falso(chamadas, erro=None):
    def abrir(req, timeout):
        chamadas.append(req)
        if erro:
            raise urllib.error.HTTPError(req.full_url, erro, "x", {}, io.BytesIO(b"{}"))
        if req.full_url.endswith("/users/@me/channels"):
            return RespostaFalsa(json.dumps({"id": "999"}).encode())
        return RespostaFalsa(b'{"id": "1"}')
    return abrir


def test_discord_envia_dm():
    chamadas, saida = [], []
    envios.enviar_discord(cfg_com(), {SEGREDO_DISCORD: "TOKEN"}, saida, abrir=urlopen_falso(chamadas))
    assert saida == [{"plataforma": "discord", "contato": "Amigo", "ok": True, "erro": ""}]
    assert chamadas[0].full_url == "https://discord.com/api/v10/users/@me/channels"
    assert json.loads(chamadas[0].data) == {"recipient_id": "123456789012345678"}
    assert chamadas[1].full_url.endswith("/channels/999/messages")
    assert json.loads(chamadas[1].data) == {"content": "bora"}
    assert chamadas[0].get_header("Authorization") == "Bot TOKEN"
    assert chamadas[0].get_header("User-agent").startswith("DiscordBot")


def test_discord_sem_token():
    saida = []
    envios.enviar_discord(cfg_com(), {}, saida)
    assert saida[0]["ok"] is False and "token" in saida[0]["erro"]


@pytest.mark.parametrize("codigo,trecho", [(401, "token do bot inválido"), (403, "servidor"),
                                           (429, "limitou"), (500, "HTTP 500")])
def test_discord_erros_amigaveis(codigo, trecho):
    saida = []
    envios.enviar_discord(cfg_com(), {SEGREDO_DISCORD: "T"}, saida, abrir=urlopen_falso([], erro=codigo))
    assert saida[0]["ok"] is False and trecho in saida[0]["erro"]


# ------------------------------------------------------------------ Email

class SMTPFalso:
    instancias: list = []

    def __init__(self, host, porta, **kw):
        self.host, self.porta, self.kw = host, porta, kw
        self.tls = False
        self.login_feito = None
        self.enviadas = []
        SMTPFalso.instancias.append(self)

    def starttls(self, context):
        self.tls = True

    def login(self, usuario, senha):
        if senha == "errada":
            raise smtplib.SMTPAuthenticationError(535, b"no")
        self.login_feito = (usuario, senha)

    def send_message(self, m):
        self.enviadas.append(m)

    def quit(self):
        pass


@pytest.fixture
def smtp_falso(monkeypatch):
    SMTPFalso.instancias = []
    monkeypatch.setattr(smtplib, "SMTP", SMTPFalso)
    monkeypatch.setattr(smtplib, "SMTP_SSL", SMTPFalso)
    return SMTPFalso


def test_email_envia_com_tls(smtp_falso):
    saida = []
    envios.enviar_email(cfg_com(), {SEGREDO_SMTP: "senha"}, saida)
    smtp = smtp_falso.instancias[0]
    assert smtp.tls is True, "nunca pode logar sem TLS"
    assert smtp.login_feito == ("eu@x.com", "senha")
    m = smtp.enviadas[0]
    assert m["To"] == "amigo@x.com" and m["Subject"] == "Bora?"
    assert "Jogador" in m["From"] and m.get_content().strip() == "bora"
    assert saida == [{"plataforma": "email", "contato": "Amigo", "ok": True, "erro": ""}]


def test_email_porta_465_usa_ssl(smtp_falso):
    cfg = cfg_com(email=EmailCfg(usuario="eu@x.com", smtp_port=465))
    envios.enviar_email(cfg, {SEGREDO_SMTP: "s"}, [])
    assert smtp_falso.instancias[0].porta == 465
    assert "context" in smtp_falso.instancias[0].kw


def test_email_senha_errada(smtp_falso):
    saida = []
    envios.enviar_email(cfg_com(), {SEGREDO_SMTP: "errada"}, saida)
    assert saida[0]["ok"] is False and "senha de app" in saida[0]["erro"]


def test_email_sem_config(smtp_falso):
    saida = []
    envios.enviar_email(cfg_com(), {}, saida)
    assert saida[0]["ok"] is False
    assert smtp_falso.instancias == []


# ------------------------------------------------- variáveis e intervalo

from datetime import datetime  # noqa: E402


@pytest.mark.parametrize("msg,esperado", [
    ("Bora {nome}! Vou jogar {jogo} às {hora}", "Bora Amigo! Vou jogar Valorant às 21:05"),
    ("Sem variáveis", "Sem variáveis"),
    ("{x} {nome.__class__} fica igual", "{x} {nome.__class__} fica igual"),
])
def test_formatar(msg, esperado):
    cfg = Config(jogo="C:/x/Valorant.exe")
    c = Contato(nome="Amigo")
    assert envios.formatar(msg, cfg, c, datetime(2026, 1, 1, 21, 5)) == esperado


@pytest.mark.parametrize("msg,esperado", [
    ("Bora, {nome}!", "Bora!"),
    ("Bora {nome}!", "Bora!"),
    ("E aí {nome}, vamos?", "E aí, vamos?"),
])
def test_formatar_sem_nome_nao_deixa_buraco(msg, esperado):
    assert envios.formatar(msg, Config(), Contato()) == esperado


def test_formatar_usa_apelido_ou_o_jogo():
    assert envios.formatar("{jogo}", Config(jogo="C:/a/Riot Client", jogo_nome="Valorant")) == "Valorant"
    assert envios.formatar("vou jogar {jogo}", Config()) == "vou jogar o jogo"


def test_mensagem_personalizada_por_contato():
    chamadas, saida = [], []
    cfg = cfg_com(mensagens=["Oi {nome}"], contatos=[
        Contato(nome="Ana", discord_id="123456789012345678"),
        Contato(nome="Bia", discord_id="223456789012345678")], intervalo_envio=0)
    envios.enviar_discord(cfg, {SEGREDO_DISCORD: "T"}, saida, abrir=urlopen_falso(chamadas))
    conteudos = [json.loads(c.data)["content"] for c in chamadas if c.full_url.endswith("/messages")]
    assert conteudos == ["Oi Ana", "Oi Bia"]


def test_intervalo_entre_envios(monkeypatch):
    esperas = []
    monkeypatch.setattr(envios.time, "sleep", esperas.append)
    cfg = cfg_com(intervalo_envio=3, contatos=[
        Contato(nome=n, discord_id=f"{i}23456789012345678") for i, n in enumerate("ABC", 1)])
    envios.enviar_discord(cfg, {SEGREDO_DISCORD: "T"}, [], abrir=urlopen_falso([]))
    assert esperas == [3, 3]  # nada antes do primeiro


# ------------------------------------------------------- testes de conexão

def test_testar_discord_devolve_nome_do_bot():
    def abrir(req, timeout):
        assert req.get_method() == "GET" and req.full_url.endswith("/users/@me")
        return RespostaFalsa(b'{"username": "callGamingBot"}')
    assert envios.testar_discord("T", abrir) == "callGamingBot"


def test_testar_discord_sem_token():
    with pytest.raises(RuntimeError, match="não configurado"):
        envios.testar_discord("")


def test_testar_discord_token_invalido():
    with pytest.raises(RuntimeError, match="inválido"):
        envios.testar_discord("T", urlopen_falso([], erro=401))


def test_testar_email(smtp_falso):
    envios.testar_email(cfg_com(), "senha")
    assert smtp_falso.instancias[0].login_feito == ("eu@x.com", "senha")
    assert smtp_falso.instancias[0].enviadas == []


def test_testar_email_senha_errada(smtp_falso):
    with pytest.raises(RuntimeError, match="senha de app"):
        envios.testar_email(cfg_com(), "errada")
