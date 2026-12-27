"""Envio silencioso no Windows: o navegador trabalha sem aparecer, sem som e sem tirar o foco do jogo.

Em vez do modo headless (um navegador diferente, que alguns sites tratam de outro jeito), abre o mesmo
Chromium do login numa área de trabalho separada do Windows, que nunca vai pra tela: sem janela, sem
Alt+Tab e sem barra de tarefas.
"""

from __future__ import annotations

import os
import subprocess  # nosec B404 - só troca onde o navegador abre
import threading
from collections.abc import Iterator
from contextlib import contextmanager

WINDOWS = os.name == "nt"
NOME = "callGamingSilencioso"
_GENERIC_ALL = 0x10000000
_area = None  # aberta enquanto o app viver; o Windows apaga quando o último dono fecha


def criar_area() -> str:
    global _area
    if _area is None:
        import ctypes
        from ctypes import wintypes as w
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.CreateDesktopW.restype = w.HANDLE
        user32.CreateDesktopW.argtypes = [w.LPCWSTR, w.LPCWSTR, w.LPVOID, w.DWORD, w.DWORD, w.LPVOID]
        _area = user32.CreateDesktopW(NOME, None, None, 0, _GENERIC_ALL, None) or None
        if _area is None:
            raise ctypes.WinError(ctypes.get_last_error())
    return NOME


def _criar_processo(programa, comando, _seg_p, _seg_t, herdar, flags, env, pasta, inicio):
    """O mesmo que _winapi.CreateProcess, mas escolhendo a área de trabalho (o subprocess não deixa)."""
    import ctypes
    from ctypes import wintypes as w

    class Inicio(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("lpReserved", w.LPWSTR), ("lpDesktop", w.LPWSTR), ("lpTitle", w.LPWSTR),
                    ("dwX", w.DWORD), ("dwY", w.DWORD), ("dwXSize", w.DWORD), ("dwYSize", w.DWORD),
                    ("dwXCountChars", w.DWORD), ("dwYCountChars", w.DWORD), ("dwFillAttribute", w.DWORD),
                    ("dwFlags", w.DWORD), ("wShowWindow", w.WORD), ("cbReserved2", w.WORD),
                    ("lpReserved2", w.LPVOID), ("hStdInput", w.HANDLE), ("hStdOutput", w.HANDLE),
                    ("hStdError", w.HANDLE)]

    class Processo(ctypes.Structure):
        _fields_ = [("hProcess", w.HANDLE), ("hThread", w.HANDLE),
                    ("dwProcessId", w.DWORD), ("dwThreadId", w.DWORD)]

    si, pi = Inicio(), Processo()
    si.cb = ctypes.sizeof(si)
    si.lpDesktop = criar_area()
    si.dwFlags, si.wShowWindow = inicio.dwFlags, inicio.wShowWindow
    for campo in ("hStdInput", "hStdOutput", "hStdError"):
        valor = getattr(inicio, campo)
        setattr(si, campo, int(valor) if valor is not None else None)
    bloco = None
    if env is not None:
        bloco = ctypes.create_unicode_buffer("".join(f"{k}={v}\0" for k, v in env.items()) + "\0")
        flags |= 0x400  # CREATE_UNICODE_ENVIRONMENT
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, w.LPVOID, w.LPVOID, w.BOOL, w.DWORD,
                                   w.LPVOID, w.LPCWSTR, w.LPVOID, w.LPVOID]
    # com saída redirecionada o subprocess manda uma lista do que herdar em vez de herdar=True
    herdar = bool(herdar or inicio.dwFlags & subprocess.STARTF_USESTDHANDLES)
    if not k32.CreateProcessW(programa, ctypes.create_unicode_buffer(comando), None, None, herdar, flags,
                              bloco, pasta, ctypes.byref(si), ctypes.byref(pi)):
        raise ctypes.WinError(ctypes.get_last_error())
    return pi.hProcess, pi.hThread, pi.dwProcessId, pi.dwThreadId


class _Winapi:
    """O _winapi de sempre, trocando a criação de processo só na thread do envio.

    O jogo pode abrir em outra thread ao mesmo tempo, e esse tem que aparecer na tela.
    """

    def __init__(self, original) -> None:
        self._original = original
        self._dona = threading.get_ident()

    def CreateProcess(self, *args):  # noqa: N802 - nome do Windows
        if threading.get_ident() == self._dona:
            return _criar_processo(*args)
        return self._original.CreateProcess(*args)

    def __getattr__(self, nome: str):
        return getattr(self._original, nome)


@contextmanager
def area_invisivel() -> Iterator[None]:
    """O que esta thread abrir aqui dentro, e tudo que isso abrir depois, fica fora da tela.

    Levanta OSError se o Windows não deixar criar a área.
    """
    criar_area()
    original = subprocess._winapi
    subprocess._winapi = _Winapi(original)
    try:
        yield
    finally:
        subprocess._winapi = original
