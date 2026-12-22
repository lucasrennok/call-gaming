"""Avisa quando sai uma versão nova, olhando o último Release do GitHub.

Só avisa e mostra o link da página do Release: o app nunca baixa nem roda nada sozinho.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request

log = logging.getLogger("callgaming")

REPO = "lucasrennok/call-gaming"
URL_API = f"https://api.github.com/repos/{REPO}/releases/latest"
PREFIXO_PAGINA = f"https://github.com/{REPO}/releases/"
RE_VERSAO = re.compile(r"^v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})$")


def versao(texto: str) -> tuple[int, int, int] | None:
    m = RE_VERSAO.match(texto.strip())
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def verificar(atual: str, abrir=urllib.request.urlopen) -> dict:
    """{"disponivel": bool, "versao": "2.1.0", "url": "..."}; em erro, disponivel=False."""
    vazio = {"disponivel": False, "versao": "", "url": ""}
    pedido = urllib.request.Request(URL_API, headers={  # URL fixa https
        "Accept": "application/vnd.github+json",
        "User-Agent": "callGaming",
    })
    try:
        with abrir(pedido, timeout=10) as r:  # nosec B310
            dado = json.loads(r.read(200_000))
    except (urllib.error.URLError, OSError, ValueError):
        log.info("não deu pra ver se tem versão nova (sem internet?)")
        return vazio
    if not isinstance(dado, dict) or dado.get("draft") or dado.get("prerelease"):
        return vazio
    tag = str(dado.get("tag_name", ""))
    nova, minha = versao(tag), versao(atual)
    url = str(dado.get("html_url", ""))
    if not nova or not minha or not url.startswith(PREFIXO_PAGINA):
        return vazio
    if nova <= minha:
        return {**vazio, "versao": ".".join(map(str, nova))}
    return {"disponivel": True, "versao": ".".join(map(str, nova)), "url": url}
