"""Envio das mensagens: Discord (bot oficial) e email (SMTP).

WhatsApp e Instagram ficam em ``navegador.py`` porque precisam de um navegador.
"""

from __future__ import annotations

import contextlib
import json
import logging
import random
import smtplib
import ssl
import urllib.error
import urllib.request
from collections.abc import Callable
from email.message import EmailMessage
from email.utils import formataddr

from callgaming.config import SEGREDO_DISCORD, SEGREDO_SMTP, Config, Contato

log = logging.getLogger("callgaming")

DISCORD_API = "https://discord.com/api/v10"
CAMPO = {"discord": "discord_id", "whatsapp": "whatsapp",
         "instagram": "instagram_url", "email": "email"}

Resultado = dict  # {"plataforma", "contato", "ok", "erro"}


def sorteia(cfg: Config) -> str:
    return random.choice(cfg.mensagens) if cfg.mensagens else "Bora jogar?"  # nosec B311


def destinos(cfg: Config, plataforma: str) -> list[Contato]:
    campo = CAMPO[plataforma]
    return [c for c in cfg.contatos if c.ativo and getattr(c, campo)]


def resultado(plataforma: str, contato: Contato, ok: bool, erro: str = "") -> Resultado:
    return {"plataforma": plataforma, "contato": contato.nome or "sem nome", "ok": ok, "erro": erro}


def tentar(saida: list[Resultado], plataforma: str, contato: Contato, fn: Callable[[], None]) -> None:
    try:
        fn()
        saida.append(resultado(plataforma, contato, True))
    except Exception as e:  # um contato com erro não pode parar os outros
        log.exception("falhou em %s (%s)", plataforma, contato.nome)
        saida.append(resultado(plataforma, contato, False, str(e)[:300] or type(e).__name__))


def falhar_todos(saida: list[Resultado], plataforma: str, alvos: list[Contato], erro: str) -> None:
    saida.extend(resultado(plataforma, c, False, erro) for c in alvos)


# ---------------------------------------------------------------- Discord

def discord_api(token: str, caminho: str, dados: dict, abrir=urllib.request.urlopen) -> dict:
    req = urllib.request.Request(  # URL fixa https
        DISCORD_API + caminho,
        data=json.dumps(dados).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bot {token}",
            "Content-Type": "application/json",
            # sem isso o Discord (Cloudflare) recusa o user agent padrão do Python
            "User-Agent": "DiscordBot (callGaming, 2.0)",
        },
    )
    try:
        with abrir(req, timeout=15) as r:  # nosec B310
            corpo = r.read()
            return json.loads(corpo) if corpo else {}
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise RuntimeError("token do bot inválido") from None
        if e.code == 403:
            raise RuntimeError("sem permissão: a pessoa precisa estar num servidor com o bot "
                               "e aceitar DMs de membros") from None
        if e.code == 429:
            raise RuntimeError("Discord limitou os envios, tente de novo em instantes") from None
        raise RuntimeError(f"Discord respondeu HTTP {e.code}") from None


def enviar_discord(cfg: Config, segredos: dict, saida: list[Resultado],
                   abrir=urllib.request.urlopen) -> None:
    alvos = destinos(cfg, "discord")
    if not alvos:
        return
    token = segredos.get(SEGREDO_DISCORD, "")
    if not token:
        falhar_todos(saida, "discord", alvos, "token do bot não configurado")
        return

    def um(c: Contato) -> None:
        canal = discord_api(token, "/users/@me/channels", {"recipient_id": c.discord_id}, abrir)
        discord_api(token, f"/channels/{canal['id']}/messages", {"content": sorteia(cfg)}, abrir)

    for c in alvos:
        tentar(saida, "discord", c, lambda c=c: um(c))


# ------------------------------------------------------------------ Email

def conectar_smtp(cfg: Config, senha: str) -> smtplib.SMTP:
    e = cfg.email
    contexto = ssl.create_default_context()
    if e.smtp_port == 465:
        smtp: smtplib.SMTP = smtplib.SMTP_SSL(e.smtp_host, e.smtp_port, context=contexto, timeout=20)
    else:
        smtp = smtplib.SMTP(e.smtp_host, e.smtp_port, timeout=20)
        smtp.starttls(context=contexto)  # nunca manda a senha sem TLS
    smtp.login(e.usuario, senha)
    return smtp


def enviar_email(cfg: Config, segredos: dict, saida: list[Resultado]) -> None:
    alvos = destinos(cfg, "email")
    if not alvos:
        return
    senha = segredos.get(SEGREDO_SMTP, "")
    if not (cfg.email.usuario and cfg.email.smtp_host and senha):
        falhar_todos(saida, "email", alvos, "email/senha SMTP não configurados")
        return
    try:
        smtp = conectar_smtp(cfg, senha)
    except smtplib.SMTPAuthenticationError:
        falhar_todos(saida, "email", alvos, "login SMTP recusado (no Gmail use uma senha de app)")
        return
    except Exception as e:
        log.exception("falhou ao conectar no SMTP")
        falhar_todos(saida, "email", alvos, f"não conectou no servidor de email: {str(e)[:200]}")
        return

    def um(c: Contato) -> None:
        m = EmailMessage()
        m["From"] = formataddr((cfg.email.remetente_nome, cfg.email.usuario))
        m["To"] = c.email
        m["Subject"] = cfg.email.assunto or "Bora jogar?"
        m.set_content(sorteia(cfg))
        smtp.send_message(m)

    try:
        for c in alvos:
            tentar(saida, "email", c, lambda c=c: um(c))
    finally:
        with contextlib.suppress(Exception):
            smtp.quit()
