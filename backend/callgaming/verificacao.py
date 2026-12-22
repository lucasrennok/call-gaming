"""Confere sozinho se está tudo pronto pra jogar.

- **Jogos que sumiram**: o .exe não existe mais, ou o jogo não aparece mais no
  lançador (Steam, Epic, Riot...) na última busca;
- **Canais**: só os que estão LIGADOS. Desligou o Discord? Ele não é testado.
  Testa de verdade o token do bot e o login do email (sem mandar mensagem nenhuma).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from callgaming import jogo
from callgaming.config import SEGREDO_DISCORD, SEGREDO_SMTP, Config, JogoSalvo

RE_STEAM = re.compile(r"^steam://(?:rungameid|run)/(\d{1,10})(?:[/?]|$)", re.IGNORECASE)
RE_EPIC = re.compile(r"^com\.epicgames\.launcher://apps/[^?]*?(?:%3A|:)([A-Za-z0-9._-]+)(?:\?|$)",
                     re.IGNORECASE)
RE_UPLAY = re.compile(r"^uplay://launch/(\d{1,10})(?:[/?]|$)", re.IGNORECASE)
RE_BNET = re.compile(r"^battlenet://([A-Za-z0-9]{1,20})$", re.IGNORECASE)
RE_RIOT = re.compile(r"--launch-product=([a-z0-9_]+)")

CAMPOS = {"discord": "discord_id", "whatsapp": "whatsapp", "instagram": "instagram_url", "email": "email"}


def chave(caminho: str, args: str) -> str:
    """Igual a ``chaveJogo`` no painel."""
    return f"{caminho.lower()}|{args}"


# ------------------------------------------------------------ jogos sumidos

def _id_uri(caminho: str) -> tuple[str, str] | None:
    """(origem, id) de um link de lançador, ou None se não for um que a busca conhece."""
    for origem, regex in (("steam", RE_STEAM), ("epic", RE_EPIC), ("ubisoft", RE_UPLAY),
                          ("battlenet", RE_BNET)):
        m = regex.match(caminho.strip())
        if m:
            ident = m.group(1).lower()
            if origem == "steam" and int(ident) >= 2**32:
                return None  # atalho de jogo de fora da Steam: não dá pra conferir
            return origem, ident
    return None


def jogo_sumiu(j: JogoSalvo, cfg: Config) -> bool:
    caminho = j.caminho.strip().strip('"')
    if not caminho:
        return False
    origens = set(cfg.jogos_detectados_origens)
    uri = _id_uri(caminho)
    if uri:
        origem, ident = uri
        if origem not in origens:
            return False  # não deu pra procurar nesse lançador: na dúvida, não acusa
        achados = {_id_uri(d.caminho) for d in cfg.jogos_detectados if d.origem == origem}
        return (origem, ident) not in achados
    if "://" in caminho:
        return False
    if not Path(caminho).exists():
        return True
    produto = RE_RIOT.search(j.args)
    if produto and "riot" in origens and Path(caminho).name.lower() == "riotclientservices.exe":
        instalados = {m.group(1) for d in cfg.jogos_detectados if d.origem == "riot"
                      for m in [RE_RIOT.search(d.args)] if m}
        return produto.group(1) not in instalados
    return False


def jogos_sumidos(cfg: Config) -> list[str]:
    """Chaves dos jogos (recentes e o atual) que não estão mais no PC."""
    lista = [JogoSalvo(nome=cfg.jogo_nome, caminho=cfg.jogo, args=cfg.jogo_args), *cfg.jogos_recentes]
    saida: list[str] = []
    for j in lista:
        k = chave(j.caminho, j.args)
        if j.caminho and k not in saida and jogo_sumiu(j, cfg):
            saida.append(k)
    return saida


def pasta_do_jogo(cfg: Config) -> str:
    """A pasta de instalação do jogo atual, se ele veio da busca automática."""
    atual = chave(cfg.jogo, cfg.jogo_args)
    return next((d.pasta for d in cfg.jogos_detectados if chave(d.caminho, d.args) == atual), "")


# --------------------------------------------------------------- verificar

@dataclass
class Item:
    area: str        # jogo | discord | whatsapp | instagram | email
    codigo: str      # o painel traduz (ex: "token_recusado")
    detalhe: str = ""


@dataclass
class Testes:
    testar_bot: Callable[[str], str]
    testar_smtp: Callable[[Config, str], None]
    sessao_salva: Callable[[Config], bool]


def assinatura(cfg: Config, segredos: dict, sessao: bool) -> str:
    """Muda quando muda algo que a verificação olha (aí ela roda de novo)."""
    dados = {
        "jogo": [cfg.jogo, cfg.jogo_args, cfg.jogos_detectados_em],
        "plataformas": cfg.plataformas.model_dump(),
        "email": [cfg.email.smtp_host, cfg.email.smtp_port, cfg.email.usuario],
        "contatos": [c.model_dump() for c in cfg.contatos],
        "segredos": [hashlib.sha256(str(segredos.get(k, "")).encode()).hexdigest()
                     for k in (SEGREDO_DISCORD, SEGREDO_SMTP)],
        "sessao": sessao,
    }
    return hashlib.sha256(json.dumps(dados, sort_keys=True).encode()).hexdigest()


def verificar(cfg: Config, segredos: dict, testes: Testes) -> dict:
    problemas: list[Item] = []

    # jogo
    if not cfg.jogo:
        problemas.append(Item("jogo", "jogo_vazio"))
    elif chave(cfg.jogo, cfg.jogo_args) in jogos_sumidos(cfg):
        problemas.append(Item("jogo", "jogo_sumiu"))
    else:
        try:
            jogo.resolver(cfg.jogo)
        except jogo.ErroJogo as e:
            problemas.append(Item("jogo", "jogo_invalido", str(e)))

    # canais: só os ligados
    p = cfg.plataformas
    for area, ligado in (("discord", p.discord), ("whatsapp", p.whatsapp),
                         ("instagram", p.instagram), ("email", p.email)):
        if not ligado:
            continue
        campo = CAMPOS[area]
        if not any(c.ativo and str(getattr(c, campo)).strip() for c in cfg.contatos):
            problemas.append(Item(area, "sem_contatos"))
        if area == "discord":
            token = segredos.get(SEGREDO_DISCORD, "")
            if not token:
                problemas.append(Item(area, "sem_token"))
            else:
                try:
                    testes.testar_bot(token)
                except Exception as e:
                    problemas.append(Item(area, "token_recusado", str(e)[:300]))
        elif area == "email":
            senha = segredos.get(SEGREDO_SMTP, "")
            if not (cfg.email.usuario and senha):
                problemas.append(Item(area, "email_incompleto"))
            else:
                try:
                    testes.testar_smtp(cfg, senha)
                except Exception as e:
                    problemas.append(Item(area, "email_recusado", str(e)[:300]))
        elif not testes.sessao_salva(cfg):
            problemas.append(Item(area, "sem_login"))

    return {"em": time.time(), "problemas": [asdict(x) for x in problemas]}
