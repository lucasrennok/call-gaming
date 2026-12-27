"""Envio em silêncio: navegador fora da tela e sem som, e o jogo sempre à vista."""

import os
import subprocess
import sys
import threading
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from callgaming import navegador, silencioso
from callgaming.config import Config


@pytest.fixture
def chromium(monkeypatch):
    """Playwright de mentira: anota como cada navegador foi aberto."""
    visto = SimpleNamespace(dentro=False, abriu=[], fechou=0, area_falha=False, escondido_falha=False)

    class Motor:
        def __enter__(self):
            escondido = visto.dentro

            def abrir(_pasta, headless, args, **_):
                if escondido and visto.escondido_falha:
                    raise RuntimeError("não abriu")
                modo = "headless" if headless else "escondido" if escondido else "janela"
                visto.abriu.append((modo, "mudo" if "--mute-audio" in args else "com som"))
                return SimpleNamespace()
            return SimpleNamespace(chromium=SimpleNamespace(launch_persistent_context=abrir))

        def __exit__(self, *_):
            visto.fechou += 1

    @contextmanager
    def area():
        if visto.area_falha:
            raise OSError("sem área")
        visto.dentro = True
        try:
            yield
        finally:
            visto.dentro = False

    api = SimpleNamespace(sync_playwright=Motor)
    monkeypatch.setitem(sys.modules, "playwright", SimpleNamespace(sync_api=api))
    monkeypatch.setitem(sys.modules, "playwright.sync_api", api)
    monkeypatch.setattr(silencioso, "area_invisivel", area)
    monkeypatch.setattr(silencioso, "WINDOWS", True)
    return visto


def _enviar(**opcoes):
    with navegador.navegador_do_envio(Config(**opcoes)):
        pass


def test_padrao_no_windows_e_escondido_e_mudo(chromium):
    _enviar()
    assert chromium.abriu == [("escondido", "mudo")] and chromium.fechou == 1


def test_mostrar_navegador_abre_a_janela(chromium):
    _enviar(mostrar_navegador=True)
    assert chromium.abriu == [("janela", "com som")]


def test_fora_do_windows_usa_headless(chromium, monkeypatch):
    monkeypatch.setattr(silencioso, "WINDOWS", False)
    _enviar()
    assert chromium.abriu == [("headless", "mudo")]


@pytest.mark.parametrize("defeito", ["area_falha", "escondido_falha"])
def test_se_nao_der_pra_esconder_continua_fora_da_tela(chromium, defeito):
    setattr(chromium, defeito, True)
    _enviar()
    assert chromium.abriu == [("headless", "mudo")]


def test_erro_no_envio_fecha_o_navegador_e_nao_abre_outro(chromium):
    # abrir de novo mandaria a mesma mensagem duas vezes
    with pytest.raises(ValueError), navegador.navegador_do_envio(Config()):
        raise ValueError("erro no meio do envio")
    assert len(chromium.abriu) == 1 and chromium.fechou == 1


def test_so_a_thread_do_envio_muda_o_lugar(monkeypatch):
    monkeypatch.setattr(silencioso, "_criar_processo", lambda *_: "fora da tela")
    troca = silencioso._Winapi(SimpleNamespace(CreateProcess=lambda *_: "na tela", OUTRA=7))
    jogo = []
    outra = threading.Thread(target=lambda: jogo.append(troca.CreateProcess()))
    outra.start()
    outra.join()
    assert troca.CreateProcess() == "fora da tela" and jogo == ["na tela"] and troca.OUTRA == 7


ONDE = ("import ctypes; u = ctypes.windll.user32; u.GetThreadDesktop.restype = ctypes.c_void_p; "
        "n = ctypes.create_unicode_buffer(99); u.GetUserObjectInformationW(ctypes.c_void_p("
        "u.GetThreadDesktop(ctypes.windll.kernel32.GetCurrentThreadId())), 2, n, 198, None); print(n.value)")


@pytest.mark.skipif(os.name != "nt", reason="áreas de trabalho só existem no Windows")
def test_no_windows_navegador_fica_fora_e_o_jogo_na_tela():
    neto = ("import ctypes, subprocess, sys; ctypes.windll.user32.GetDesktopWindow(); "
            f"print(subprocess.check_output([sys.executable, '-c', {ONDE!r}], text=True))")

    def area(codigo):
        return subprocess.run([sys.executable, "-c", codigo], stdout=subprocess.PIPE,
                              stdin=subprocess.DEVNULL, text=True, timeout=60).stdout.strip()

    jogo = []
    with silencioso.area_invisivel():
        outra = threading.Thread(target=lambda: jogo.append(area(ONDE)))
        outra.start()
        dentro = area(neto)
        outra.join()
    assert dentro == silencioso.NOME
    assert jogo and jogo[0] != silencioso.NOME
    assert area(ONDE) != silencioso.NOME
