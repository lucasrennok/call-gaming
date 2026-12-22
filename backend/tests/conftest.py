import pytest
from fastapi.testclient import TestClient

from callgaming.api import criar_app
from callgaming.config import Armazem

BASE = "http://127.0.0.1:8765"


@pytest.fixture(autouse=True)
def pasta_isolada(tmp_path, monkeypatch):
    """Nenhum teste encosta na pasta de dados real."""
    monkeypatch.setenv("CALLGAMING_DATA", str(tmp_path / "dados"))
    monkeypatch.delenv("CALLGAMING_DEV", raising=False)
    return tmp_path / "dados"


@pytest.fixture
def armazem(pasta_isolada):
    return Armazem(pasta_isolada)


class Falsos:
    def __init__(self):
        self.envios = []
        self.jogos = []
        self.logins = 0
        self.erro_jogo = None
        self.detectados = []
        self.buscas = 0

    def detectar(self):
        self.buscas += 1
        return list(self.detectados)

    def enviar(self, cfg, segredos):
        self.envios.append((cfg, segredos))
        return [{"plataforma": "discord", "contato": "x", "ok": True, "erro": ""}]

    def abrir_jogo(self, alvo, args):
        if self.erro_jogo:
            raise self.erro_jogo
        self.jogos.append((alvo, args))

    def iniciar_login(self, cfg):
        self.logins += 1
        return self.logins == 1


@pytest.fixture
def falsos():
    return Falsos()


@pytest.fixture
def app(armazem, falsos):
    return criar_app(armazem, porta=8765, enviar=falsos.enviar, abrir_jogo=falsos.abrir_jogo,
                     iniciar_login=falsos.iniciar_login, detectar_jogos=falsos.detectar,
                     web=False)


@pytest.fixture
def cru(app):
    """Cliente sem o token de sessão."""
    return TestClient(app, base_url=BASE)


@pytest.fixture
def cliente(app):
    c = TestClient(app, base_url=BASE)
    c.headers["X-Token"] = c.get("/api/sessao").json()["token"]
    return c
