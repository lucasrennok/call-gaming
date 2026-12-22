"""Integração com o sistema: jogo já aberto, iniciar com o Windows e atalho.

- **Jogo já aberto**: olha os processos (psutil) antes de abrir o jogo de novo.
- **Iniciar com o Windows**: um valor em ``HKCU\\...\\CurrentVersion\\Run`` (só do usuário,
  sem precisar de administrador). Só funciona no ``.exe``; é a config quem manda:
  desligou a opção, o valor sai do registro.
- **Atalho na área de trabalho**: um ``.lnk`` criado pelo PowerShell (WScript.Shell).
"""

from __future__ import annotations

import logging
import os
import subprocess  # nosec B404 - só pra criar o atalho, com comando fixo
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

log = logging.getLogger("callgaming")

NOME_RUN = "callGaming"
CHAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
ARG_INICIO = "--sem-navegador"


# ------------------------------------------------------------ jogo aberto

def _normal(caminho: str | Path) -> str:
    return os.path.normcase(os.path.normpath(str(caminho)))


def _exes_abertos() -> Iterable[str]:  # pragma: no cover - depende da máquina
    import psutil

    for p in psutil.process_iter(["exe"]):
        exe = p.info.get("exe")
        if exe:
            yield exe


def jogo_aberto(alvo: str, pasta: str = "",
                processos: Callable[[], Iterable[str]] = _exes_abertos) -> bool:
    """Se o jogo já está rodando.

    - ``pasta`` (vem da busca de jogos): algum processo rodando de dentro dela;
    - senão, um ``.exe`` configurado: aquele mesmo .exe rodando.

    Lançadores (Riot Client, Steam...) não contam: eles ficam abertos o tempo todo.
    """
    alvo = alvo.strip().strip('"')
    pasta_norm = _normal(pasta) if pasta else ""
    exe_norm = _normal(alvo) if alvo.lower().endswith(".exe") and "://" not in alvo else ""
    if exe_norm and Path(alvo).name.lower() == "riotclientservices.exe":
        exe_norm = ""  # o cliente da Riot fica aberto mesmo sem jogo nenhum
    if not pasta_norm and not exe_norm:
        return False
    try:
        for exe in processos():
            atual = _normal(exe)
            if exe_norm and atual == exe_norm:
                return True
            if pasta_norm and atual.startswith(pasta_norm + os.sep):
                return True
    except Exception:  # sem permissão pra ver algum processo etc.: abre o jogo normalmente
        log.exception("não consegui ver os processos abertos")
    return False


# ----------------------------------------------------- iniciar com o Windows

class RegistroRun:
    """Lê e grava o valor do callGaming na chave Run do usuário (só Windows)."""

    def ler(self) -> str | None:  # pragma: no cover - só existe no Windows
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as chave:
                return str(winreg.QueryValueEx(chave, NOME_RUN)[0])
        except OSError:
            return None

    def gravar(self, comando: str) -> None:  # pragma: no cover - só existe no Windows
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as chave:
            winreg.SetValueEx(chave, NOME_RUN, 0, winreg.REG_SZ, comando)

    def apagar(self) -> None:  # pragma: no cover - só existe no Windows
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN, 0, winreg.KEY_SET_VALUE) as chave:
                winreg.DeleteValue(chave, NOME_RUN)
        except FileNotFoundError:
            pass


def comando_inicio(exe: Path) -> str:
    return f'"{exe}" {ARG_INICIO}'


def suporta_inicio(exe: Path | None) -> bool:
    return sys.platform == "win32" and exe is not None


def inicio_ativo(registro: RegistroRun, exe: Path | None) -> bool:
    """Se o Windows vai abrir ESTE .exe ao entrar (o caminho tem que bater)."""
    if exe is None:
        return False
    return registro.ler() == comando_inicio(exe)


def aplicar_inicio(ligar: bool, registro: RegistroRun, exe: Path | None) -> bool:
    """Deixa o registro igual à opção. Retorna se ficou ativo.

    Também corrige quando o .exe mudou de lugar (o valor antigo apontaria pro nada).
    """
    if exe is None:
        return False
    atual = registro.ler()
    if ligar:
        if atual != comando_inicio(exe):
            registro.gravar(comando_inicio(exe))
            log.info("iniciar com o Windows: ligado")
        return True
    if atual is not None:
        registro.apagar()
        log.info("iniciar com o Windows: desligado")
    return False


# ------------------------------------------------------------------ atalho

# Os caminhos chegam por variável de ambiente e o script só os LÊ: nada vira código.
SCRIPT_ATALHO = (
    "$ErrorActionPreference = 'Stop'; "
    "$destino = Join-Path ([Environment]::GetFolderPath('Desktop')) 'callGaming.lnk'; "
    "$atalho = (New-Object -ComObject WScript.Shell).CreateShortcut($destino); "
    "$atalho.TargetPath = $env:CALLGAMING_EXE; "
    "$atalho.WorkingDirectory = Split-Path -Parent $env:CALLGAMING_EXE; "
    "$atalho.IconLocation = $env:CALLGAMING_EXE + ',0'; "
    "$atalho.Save(); "
    "Write-Output $destino"
)


def criar_atalho(exe: Path, rodar: Callable[..., subprocess.CompletedProcess] = subprocess.run) -> str:
    """Cria (ou atualiza) o atalho na área de trabalho e devolve onde ficou."""
    comando = ["powershell", "-NoProfile", "-NonInteractive", "-Command", SCRIPT_ATALHO]
    feito = rodar(comando, env={**os.environ, "CALLGAMING_EXE": str(exe)}, capture_output=True,  # nosec B603 B607
                  text=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if feito.returncode != 0:
        raise RuntimeError((feito.stderr or "").strip()[:300] or "PowerShell falhou")
    return (feito.stdout or "").strip()
