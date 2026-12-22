import io
import json
import urllib.error

from callgaming import atualizacao


def resposta(dado):
    class R(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    return lambda pedido, timeout: R(json.dumps(dado).encode())


URL = "https://github.com/lucasrennok/call-gaming/releases/tag/v2.1.0"


def test_tem_versao_nova():
    r = atualizacao.verificar("2.0.0", resposta({"tag_name": "v2.1.0", "html_url": URL}))
    assert r == {"disponivel": True, "versao": "2.1.0", "url": URL}


def test_mesma_versao_ou_mais_velha():
    assert not atualizacao.verificar("2.1.0", resposta({"tag_name": "v2.1.0", "html_url": URL}))["disponivel"]
    velho = resposta({"tag_name": "v2.9.9", "html_url": URL})
    assert not atualizacao.verificar("2.10.0", velho)["disponivel"]


def test_ignora_link_de_fora_do_repo():
    r = atualizacao.verificar("2.0.0", resposta({"tag_name": "v9.0.0", "html_url": "https://evil.com/x"}))
    assert r["disponivel"] is False


def test_ignora_pre_release_e_tag_estranha():
    assert not atualizacao.verificar("2.0.0", resposta(
        {"tag_name": "v3.0.0", "html_url": URL, "prerelease": True}))["disponivel"]
    assert not atualizacao.verificar("2.0.0", resposta({"tag_name": "latest", "html_url": URL}))["disponivel"]


def test_sem_internet():
    def falha(pedido, timeout):
        raise urllib.error.URLError("offline")

    assert atualizacao.verificar("2.0.0", falha)["disponivel"] is False
