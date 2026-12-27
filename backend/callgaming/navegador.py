"""WhatsApp Web e Instagram por um navegador em silêncio (Playwright).

O login é feito uma vez numa janela normal; a sessão fica salva num perfil
próprio na pasta de dados e é reaproveitada nos envios em segundo plano.
"""

from __future__ import annotations

import logging
import os
import subprocess  # nosec B404
import threading
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from urllib.parse import quote

from callgaming import silencioso
from callgaming.config import Config, pasta_dados
from callgaming.envios import Resultado, destinos, falhar_todos, pausa, sorteia, tentar
from callgaming.i18n import t

log = logging.getLogger("callgaming")

# O jogo abre antes e fica na frente: sem isso o Chromium deixa a página do envio
# em câmera lenta (timers e renderização de janela em segundo plano).
ARGS_CHROMIUM = [
    "--disable-blink-features=AutomationControlled",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
]

# Quanto esperar (ms) o texto aparecer na caixa e a mensagem sair
ESPERA_TEXTO = 20000
ESPERA_ENVIO = 20000

# JS que lê o texto da última caixa de mensagem que bate com o seletor
_TEXTO_DA_CAIXA = """sel => {
    const caixas = document.querySelectorAll(sel);
    const caixa = caixas[caixas.length - 1];
    return caixa ? caixa.innerText.trim() : null;
}"""

UA_PADRAO = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# O perfil só pode ser aberto por um navegador por vez
_trava_perfil = threading.Lock()
_login_aberto = threading.Event()


def perfil(cfg: Config) -> Path:
    return Path(cfg.perfil_dir) if cfg.perfil_dir else pasta_dados() / "perfil_navegador"


def sessao_salva(cfg: Config) -> bool:
    """Se já existe um perfil com dados (ou seja, já fez login alguma vez)."""
    pasta = perfil(cfg)
    return pasta.is_dir() and any(pasta.iterdir())


def login_aberto() -> bool:
    return _login_aberto.is_set()


@contextmanager
def reservar_perfil() -> Iterator[None]:
    """Garante que nenhum navegador está usando o perfil (pra poder apagar)."""
    if _login_aberto.is_set() or not _trava_perfil.acquire(blocking=False):
        raise RuntimeError(t("dados_em_uso"))
    try:
        yield
    finally:
        _trava_perfil.release()


def instalar_chromium() -> None:
    """Baixa o Chromium do Playwright (necessário também no executável)."""
    from playwright._impl._driver import compute_driver_executable, get_driver_env

    exe = compute_driver_executable()
    cmd = [str(x) for x in exe] if isinstance(exe, (tuple, list)) else [str(exe)]
    extra = {"creationflags": 0x08000000} if os.name == "nt" else {}  # sem janela de console
    comando = [*cmd, "install", "chromium"]
    subprocess.run(comando, env=get_driver_env(), check=True, capture_output=True,  # nosec B603
                   timeout=600, **extra)


def abrir_contexto(p, cfg: Config, headless: bool, mudo: bool = False):
    pasta = perfil(cfg)
    pasta.mkdir(parents=True, exist_ok=True)
    opcoes = dict(
        headless=headless,
        user_agent=cfg.user_agent or UA_PADRAO,
        viewport={"width": 1280, "height": 800},
        locale="pt-BR",
        ignore_default_args=["--enable-automation"],
        args=[*ARGS_CHROMIUM, "--mute-audio"] if mudo else ARGS_CHROMIUM,
    )
    try:
        return p.chromium.launch_persistent_context(str(pasta), **opcoes)
    except Exception as e:
        if "Executable doesn't exist" not in str(e):
            raise
        log.info("Chromium não encontrado, instalando...")
        instalar_chromium()
        return p.chromium.launch_persistent_context(str(pasta), **opcoes)


def _ligar(cfg: Config, headless: bool = False, escondido: bool = False):
    """Liga o Playwright e abre o navegador. Escondido, os dois nascem fora da tela."""
    from playwright.sync_api import sync_playwright

    motor = sync_playwright()
    with silencioso.area_invisivel() if escondido else nullcontext():
        p = motor.__enter__()
    try:
        return motor, abrir_contexto(p, cfg, headless=headless, mudo=headless or escondido)
    except BaseException:
        motor.__exit__(None, None, None)
        raise


def _ligar_em_silencio(cfg: Config):
    """Escondido no Windows. Se não der, ou em outro sistema, headless: nunca aparece na tela."""
    if silencioso.WINDOWS:
        try:
            return _ligar(cfg, escondido=True)
        except Exception:
            log.warning("não deu pra esconder o navegador, usando o modo headless", exc_info=True)
    return _ligar(cfg, headless=True)


@contextmanager
def navegador_do_envio(cfg: Config) -> Iterator:
    motor, ctx = _ligar(cfg) if cfg.mostrar_navegador else _ligar_em_silencio(cfg)
    try:
        yield ctx
    finally:
        motor.__exit__(None, None, None)


def _esperar(page, condicao_js: str, seletor: str, timeout: int) -> bool:
    """Espera a condição sobre o texto da caixa; False se o tempo acabar."""
    try:
        page.wait_for_function(condicao_js, arg=seletor, timeout=timeout)
        return True
    except Exception:
        return False


def _caixa_com_texto(seletor: str) -> str:
    return f"sel => {{ const t = ({_TEXTO_DA_CAIXA})(sel); return t !== null && t.length > 0; }}"


def _caixa_vazia(seletor: str) -> str:
    return f"sel => {{ const t = ({_TEXTO_DA_CAIXA})(sel); return t !== null && t.length === 0; }}"


def _whatsapp(page, numero: str, texto: str) -> None:
    page.goto(f"https://web.whatsapp.com/send?phone={quote(numero)}&text={quote(texto)}")
    seletor = 'footer div[contenteditable="true"]'
    page.wait_for_selector(f"{seletor}, canvas[aria-label], div[data-ref]", timeout=90000)
    if page.locator(seletor).count() == 0:
        raise RuntimeError(t("whatsapp_deslogado"))
    caixa = page.locator(seletor).last

    # 1. espera o WhatsApp pôr o texto do link na caixa; se não puser, digita
    if not _esperar(page, _caixa_com_texto(seletor), seletor, ESPERA_TEXTO):
        caixa.click()
        page.keyboard.type(texto, delay=20)

    # 2. envia e confirma: a caixa esvazia quando a mensagem sai
    caixa.press("Enter")
    if not _esperar(page, _caixa_vazia(seletor), seletor, ESPERA_ENVIO):
        raise RuntimeError(t("whatsapp_nao_enviou"))

    # 3. espera o reloginho de "enviando" sumir antes de fechar o navegador
    try:
        page.wait_for_selector('[data-icon="msg-time"]', state="detached", timeout=ESPERA_ENVIO + 10000)
    except Exception:
        raise RuntimeError(t("whatsapp_nao_enviou")) from None
    page.wait_for_timeout(1000)


def _instagram(page, url: str, texto: str) -> None:
    page.goto(url)
    seletor = 'div[role="textbox"]'
    try:
        page.wait_for_selector(seletor, timeout=60000)
    except Exception:
        if "/accounts/login" in page.url or "/challenge" in page.url:
            raise RuntimeError(t("instagram_login")) from None
        raise
    caixa = page.locator(seletor).last
    caixa.click()
    page.keyboard.type(texto, delay=25)
    if not _esperar(page, _caixa_com_texto(seletor), seletor, ESPERA_TEXTO):
        raise RuntimeError(t("instagram_nao_enviou"))
    caixa.press("Enter")
    if not _esperar(page, _caixa_vazia(seletor), seletor, ESPERA_ENVIO):
        raise RuntimeError(t("instagram_nao_enviou"))
    page.wait_for_timeout(2500)  # o Instagram não mostra "enviando"; dá tempo de sair


def enviar_navegador(cfg: Config, saida: list[Resultado]) -> None:
    tarefas = []
    if cfg.plataformas.whatsapp:
        tarefas += [("whatsapp", c, lambda pg, c=c: _whatsapp(pg, c.whatsapp, sorteia(cfg, c)))
                    for c in destinos(cfg, "whatsapp")]
    if cfg.plataformas.instagram:
        tarefas += [("instagram", c, lambda pg, c=c: _instagram(pg, c.instagram_url, sorteia(cfg, c)))
                    for c in destinos(cfg, "instagram")]
    if not tarefas:
        return

    def falhar(msg: str) -> None:
        for plat, c, _ in tarefas:
            falhar_todos(saida, plat, [c], msg)

    if login_aberto():
        falhar(t("feche_login"))
        return
    if not _trava_perfil.acquire(timeout=120):
        falhar(t("envio_rodando"))
        return
    try:
        with navegador_do_envio(cfg) as ctx:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            for i, (plat, c, fn) in enumerate(tarefas):
                pausa(cfg, i)
                tentar(saida, plat, c, lambda fn=fn: fn(page))
            ctx.close()
    except Exception as e:
        log.exception("falhou ao abrir o navegador")
        falhar(t("navegador_falhou", erro=str(e)[:200]))
    finally:
        _trava_perfil.release()


def iniciar_login(cfg: Config) -> bool:
    """Abre o navegador com janela numa thread. Retorna False se já está aberto."""
    if not _trava_perfil.acquire(blocking=False):
        return False
    _login_aberto.set()

    def rodar() -> None:
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                ctx = abrir_contexto(p, cfg, headless=False)
                pagina = ctx.pages[0] if ctx.pages else ctx.new_page()
                pagina.goto("https://web.whatsapp.com")
                if cfg.plataformas.instagram:
                    ctx.new_page().goto("https://www.instagram.com")
                ctx.wait_for_event("close", timeout=0)
        except Exception:
            log.exception("falhou no login")
        finally:
            _login_aberto.clear()
            _trava_perfil.release()

    threading.Thread(target=rodar, daemon=True, name="login").start()
    return True
