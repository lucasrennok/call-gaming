"""Envio pelo WhatsApp/Instagram com o Playwright de verdade, contra páginas falsas.

Pulado se o Chromium do Playwright não estiver instalado (como no CI).
"""

import pytest

from callgaming import navegador

WHATSAPP_FALSO = """
<footer><div contenteditable="true" id="caixa"></div></footer>
<div id="msgs"></div>
<script>
  const caixa = document.getElementById("caixa");
  const texto = new URLSearchParams(location.search).get("text");
  window.enviadas = [];
  // o WhatsApp põe o texto do link na caixa depois de um tempo (mais ainda em 2º plano)
  setTimeout(() => { caixa.innerText = texto; }, ATRASO_TEXTO);
  caixa.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || IGNORA_ENTER) return;
    e.preventDefault();
    const t = caixa.innerText.trim();
    if (!t) return;
    caixa.innerText = "";
    window.enviadas.push(t);
    const relogio = document.createElement("span");
    relogio.setAttribute("data-icon", "msg-time");   // "enviando..."
    document.getElementById("msgs").appendChild(relogio);
    setTimeout(() => relogio.remove(), 800);
  });
</script>
"""

INSTAGRAM_FALSO = """
<div role="textbox" contenteditable="true" id="caixa"></div>
<script>
  const caixa = document.getElementById("caixa");
  window.enviadas = [];
  caixa.addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    window.enviadas.push(caixa.innerText.trim());
    caixa.innerText = "";
  });
</script>
"""


@pytest.fixture
def pagina(monkeypatch):
    sync_api = pytest.importorskip("playwright.sync_api")
    monkeypatch.setattr(navegador, "ESPERA_TEXTO", 4000)
    monkeypatch.setattr(navegador, "ESPERA_ENVIO", 3000)
    with sync_api.sync_playwright() as p:
        try:
            navegador_ = p.chromium.launch()
        except Exception:
            pytest.skip("Chromium do Playwright não instalado")
        page = navegador_.new_page()
        yield page
        navegador_.close()


def servir(page, html: str, **trocas):
    for chave, valor in trocas.items():
        html = html.replace(chave, str(valor))
    page.route(lambda url: True, lambda rota: rota.fulfill(status=200, content_type="text/html", body=html))


def test_whatsapp_espera_o_texto_aparecer_antes_do_enter(pagina):
    # antes: Enter depois de 1,5 s fixos, com a caixa ainda vazia -> nada saía
    servir(pagina, WHATSAPP_FALSO, ATRASO_TEXTO=2500, IGNORA_ENTER="false")
    navegador._whatsapp(pagina, "5519999999999", "bora jogar")
    assert pagina.evaluate("window.enviadas") == ["bora jogar"]
    assert pagina.locator('[data-icon="msg-time"]').count() == 0  # esperou sair


def test_whatsapp_digita_se_o_texto_nunca_aparecer(pagina):
    servir(pagina, WHATSAPP_FALSO, ATRASO_TEXTO=999999, IGNORA_ENTER="false")
    navegador._whatsapp(pagina, "5519999999999", "bora jogar")
    assert pagina.evaluate("window.enviadas") == ["bora jogar"]


def test_whatsapp_avisa_quando_nao_confirma_o_envio(pagina):
    # antes: fechava e marcava "Enviado" mesmo sem a mensagem sair
    servir(pagina, WHATSAPP_FALSO, ATRASO_TEXTO=0, IGNORA_ENTER="true")
    with pytest.raises(RuntimeError, match="não confirmou o envio"):
        navegador._whatsapp(pagina, "5519999999999", "bora jogar")


def test_instagram_confirma_o_envio(pagina):
    servir(pagina, INSTAGRAM_FALSO)
    navegador._instagram(pagina, "https://www.instagram.com/direct/t/123/", "bora jogar")
    assert pagina.evaluate("window.enviadas") == ["bora jogar"]


def test_chromium_nao_deixa_a_pagina_lenta_em_segundo_plano():
    for arg in ("--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding"):
        assert arg in navegador.ARGS_CHROMIUM
