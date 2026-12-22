import pytest
from fastapi.testclient import TestClient

from callgaming.api import criar_app
from callgaming.config import Armazem
from callgaming.detectar import Deteccao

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
        self.origens = ["steam", "epic", "riot", "gog", "ubisoft", "battlenet", "ea"]
        self.buscas = 0
        self.abertos = set()       # caminhos de jogos "rodando"
        self.registro = {}         # chave Run falsa
        self.exe = None            # caminho do .exe (None = rodando como código)
        self.atalhos = []
        self.versao_github = {"disponivel": False, "versao": "", "url": ""}
        self.bot_ok = True
        self.smtp_ok = True
        self.sessao = False

    def detectar(self):
        self.buscas += 1
        return Deteccao(list(self.detectados), list(self.origens))

    def jogo_aberto(self, alvo, pasta):
        return alvo in self.abertos or (pasta and pasta in self.abertos)

    def criar_atalho(self, exe):
        self.atalhos.append(exe)
        return "C:/Users/x/Desktop/callGaming.lnk"

    def ver_atualizacao(self, atual):
        return dict(self.versao_github)

    def testar_bot(self, token):
        if not self.bot_ok:
            raise RuntimeError("token do bot inválido")
        return "Bot"

    def testar_smtp(self, cfg, senha):
        if not self.smtp_ok:
            raise RuntimeError("senha recusada")

    def sessao_salva(self, cfg):
        return self.sessao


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


class RegistroFalso:
    def __init__(self, falsos):
        self.f = falsos

    def ler(self):
        return self.f.registro.get("callGaming")

    def gravar(self, comando):
        self.f.registro["callGaming"] = comando

    def apagar(self):
        self.f.registro.pop("callGaming", None)


@pytest.fixture
def falsos():
    return Falsos()


@pytest.fixture
def app(armazem, falsos):
    return criar_app(armazem, porta=8765, enviar=falsos.enviar, abrir_jogo=falsos.abrir_jogo,
                     iniciar_login=falsos.iniciar_login, detectar_jogos=falsos.detectar,
                     jogo_aberto=falsos.jogo_aberto, registro_inicio=RegistroFalso(falsos),
                     caminho_exe=lambda: falsos.exe, eh_executavel=lambda: falsos.exe is not None,
                     criar_atalho=falsos.criar_atalho, ver_atualizacao=falsos.ver_atualizacao,
                     testar_bot=falsos.testar_bot, testar_smtp=falsos.testar_smtp,
                     sessao_salva=falsos.sessao_salva, web=False)


@pytest.fixture
def cru(app):
    """Cliente sem o token de sessão."""
    return TestClient(app, base_url=BASE)


@pytest.fixture
def cliente(app):
    c = TestClient(app, base_url=BASE)
    c.headers["X-Token"] = c.get("/api/sessao").json()["token"]
    return c
