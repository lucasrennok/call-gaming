"""Onde o app guarda as coisas, como apagar tudo e como se desinstalar.

Tudo que o callGaming cria fica na pasta de dados (``%LOCALAPPDATA%\\callGaming``):

- ``config.json``: jogo, contatos, mensagens...
- ``.env``: token do bot e senha do email
- ``perfil_navegador/``: sessão do WhatsApp/Instagram (cookies, histórico, cache)
- ``callgaming.log``: registro de erros
- ``navegador-chromium/``: o Chromium baixado pelo .exe (no modo código fica no
  lugar padrão do Playwright, compartilhado com outros programas)
"""

from __future__ import annotations

import base64
import logging
import os
import shutil
import subprocess  # nosec B404 - só para o .exe se apagar depois de fechar
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from callgaming.config import pasta_dados

log = logging.getLogger("callgaming")

PASTA_CHROMIUM = "navegador-chromium"
ARQUIVO_LOG = "callgaming.log"


def eh_executavel() -> bool:
    return bool(getattr(sys, "frozen", False))


def caminho_executavel() -> Path | None:
    return Path(sys.executable).resolve() if eh_executavel() else None


def configurar_chromium() -> None:
    """No .exe, o Chromium vai pra dentro da pasta de dados, assim a desinstalação
    completa leva ele junto (em vez de deixar ~300 MB perdidos no PC)."""
    if eh_executavel():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(pasta_dados() / PASTA_CHROMIUM))


# --------------------------------------------------------------------- log

def abrir_log(pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = RotatingFileHandler(pasta / ARQUIVO_LOG, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    arquivo.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger().addHandler(arquivo)


def fechar_log(pasta: Path) -> bool:
    """Fecha o arquivo de log que está dentro da pasta (no Windows, arquivo aberto
    não pode ser apagado). Retorna se havia um aberto."""
    raiz = logging.getLogger()
    havia = False
    for h in list(raiz.handlers):
        nome = getattr(h, "baseFilename", None)
        if nome and Path(nome).resolve().parent == pasta.resolve():
            raiz.removeHandler(h)
            h.close()
            havia = True
    return havia


# ------------------------------------------------------------ apagar dados

def eh_perfil_chromium(pasta: Path) -> bool:
    """Só apaga uma pasta de perfil escolhida pela pessoa se ela parecer mesmo um
    perfil do Chromium (evita apagar uma pasta qualquer por engano)."""
    return pasta.is_dir() and (pasta / "Local State").is_file()


def _remover(item: Path) -> None:
    if item.is_dir() and not item.is_symlink():
        shutil.rmtree(item)
    else:
        item.unlink(missing_ok=True)


def apagar_dados(pasta: Path, perfil_extra: Path | None = None) -> list[str]:
    """Apaga config, segredos, sessão do navegador, logs e temporários.

    Mantém só o Chromium baixado (é programa, não dado seu). Retorna o que apagou.
    """
    apagados: list[str] = []
    reabrir = fechar_log(pasta)
    try:
        if pasta.is_dir():
            for item in sorted(pasta.iterdir()):
                if item.name == PASTA_CHROMIUM:
                    continue
                _remover(item)
                apagados.append(item.name)
        fora_da_pasta = perfil_extra and perfil_extra.resolve() != (pasta / "perfil_navegador").resolve()
        if fora_da_pasta and eh_perfil_chromium(perfil_extra):
            _remover(perfil_extra)
            apagados.append(str(perfil_extra))
    finally:
        if reabrir:
            abrir_log(pasta)
    return apagados


# ------------------------------------------------------------- desinstalar

# Roda escondido depois que o app fecha: espera o processo sair (o Windows não
# deixa apagar um .exe em uso), apaga o .exe e, se pedido, a pasta de dados.
# Os caminhos chegam por variáveis de ambiente, que o script só LÊ: um caminho
# com espaço, aspas ou "$" nunca vira código.
SCRIPT_DESINSTALAR = r"""
Wait-Process -Id ([int]$env:CALLGAMING_PID) -ErrorAction SilentlyContinue
foreach ($alvo in @($env:CALLGAMING_EXE, $env:CALLGAMING_DADOS)) {
    if (-not $alvo) { continue }
    for ($i = 0; $i -lt 40; $i++) {
        try {
            if (Test-Path -LiteralPath $alvo) {
                Remove-Item -LiteralPath $alvo -Recurse -Force -ErrorAction Stop
            }
            break
        } catch { Start-Sleep -Milliseconds 500 }
    }
}
"""


def comando_desinstalar(exe: Path, dados: Path | None, pid: int) -> tuple[list[str], dict[str, str]]:
    """Comando do PowerShell e o ambiente com os caminhos."""
    codificado = base64.b64encode(SCRIPT_DESINSTALAR.encode("utf-16-le")).decode("ascii")
    comando = ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
               "-EncodedCommand", codificado]
    ambiente = {**os.environ, "CALLGAMING_PID": str(pid), "CALLGAMING_EXE": str(exe),
                "CALLGAMING_DADOS": str(dados) if dados else ""}
    return comando, ambiente


def agendar_desinstalacao(apagar_dados_tambem: bool) -> None:
    """Agenda a remoção do .exe (e dos dados) pra logo depois que o app fechar."""
    exe = caminho_executavel()
    if exe is None:
        raise RuntimeError("só no executável")
    dados = pasta_dados() if apagar_dados_tambem else None
    if dados:
        fechar_log(dados)
    extra = {"creationflags": 0x00000008 | 0x08000000} if os.name == "nt" else {}  # DETACHED + NO_WINDOW
    comando, ambiente = comando_desinstalar(exe, dados, os.getpid())
    subprocess.Popen(comando, env=ambiente, stdin=subprocess.DEVNULL,  # nosec B603 B607
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, **extra)
