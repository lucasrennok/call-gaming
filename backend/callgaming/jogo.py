"""Abre o jogo configurado."""

from __future__ import annotations

import os
import shlex
import subprocess  # nosec B404
import sys
from pathlib import Path

from callgaming.i18n import t

ESQUEMAS = ("steam://", "com.epicgames.launcher://", "uplay://", "battlenet://")
EXTENSOES = (".exe", ".lnk", ".url")
LANCADORES_NA_PASTA = ("RiotClientServices.exe",)


class ErroJogo(Exception):
    pass


def nome_amigavel(caminho: str, apelido: str = "") -> str:
    """Nome pra mostrar e usar nas mensagens: o apelido, ou algo tirado do caminho."""
    if apelido.strip():
        return apelido.strip()
    v = caminho.strip().strip('"')
    if not v:
        return ""
    if v.lower().startswith("steam://"):
        return "Steam"
    if v.lower().startswith("com.epicgames.launcher://"):
        return "Epic Games"
    if v.lower().startswith("uplay://"):
        return "Ubisoft Connect"
    if v.lower().startswith("battlenet://"):
        return "Battle.net"
    ultimo = [p for p in v.replace("\\", "/").split("/") if p]
    ultimo = ultimo[-1] if ultimo else v
    if ultimo.lower() in ("riotclientservices.exe", "riot client"):
        return "Riot Client"
    for ext in EXTENSOES:
        if ultimo.lower().endswith(ext):
            return ultimo[: -len(ext)]
    return ultimo


def resolver(alvo: str) -> tuple[str, Path | str]:
    """Diz como abrir: ('uri', link) ou ('arquivo', caminho). Erro se inválido."""
    alvo = alvo.strip().strip('"')
    if not alvo:
        raise ErroJogo(t("jogo_configure"))
    if alvo.lower().startswith(ESQUEMAS):
        return "uri", alvo
    if "://" in alvo:
        raise ErroJogo(t("jogo_esquema"))
    caminho = Path(alvo)
    if caminho.is_dir():
        for nome in LANCADORES_NA_PASTA:
            if (caminho / nome).is_file():
                return "arquivo", caminho / nome
        raise ErroJogo(t("jogo_sem_lancador", pasta=caminho))
    if not caminho.is_file():
        raise ErroJogo(t("jogo_nao_achei", arquivo=caminho))
    if caminho.suffix.lower() not in EXTENSOES:
        raise ErroJogo(t("jogo_extensao"))
    return "arquivo", caminho


def _abrir_padrao(alvo: str) -> None:
    if sys.platform == "win32":
        os.startfile(alvo)  # nosec B606
    else:
        subprocess.Popen(["xdg-open", alvo])  # nosec B603 B607


def abrir_jogo(alvo: str, args: str = "") -> None:
    tipo, valor = resolver(alvo)
    if tipo == "uri" or Path(valor).suffix.lower() in (".lnk", ".url"):
        _abrir_padrao(str(valor))
        return
    caminho = Path(valor)
    lista = shlex.split(args, posix=sys.platform != "win32") if args else []
    subprocess.Popen([str(caminho), *lista], cwd=str(caminho.parent))  # nosec B603
