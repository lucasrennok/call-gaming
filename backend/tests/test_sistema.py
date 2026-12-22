import os
import subprocess
from pathlib import Path

import pytest

from callgaming import sistema

# ------------------------------------------------------------ jogo aberto

def test_jogo_aberto_pela_pasta(tmp_path):
    pasta = tmp_path / "VALORANT" / "live"
    exe = pasta / "ShooterGame" / "VALORANT-Win64-Shipping.exe"
    assert sistema.jogo_aberto("C:/Riot/RiotClientServices.exe", str(pasta), lambda: [str(exe)])


def test_pasta_parecida_nao_conta(tmp_path):
    pasta = tmp_path / "Jogo"
    vizinho = tmp_path / "Jogo2" / "jogo.exe"
    assert not sistema.jogo_aberto("steam://rungameid/1", str(pasta), lambda: [str(vizinho)])


def test_jogo_aberto_pelo_exe(tmp_path):
    exe = tmp_path / "Jogo.exe"
    assert sistema.jogo_aberto(f'"{exe}"', "", lambda: [str(exe)])
    assert not sistema.jogo_aberto(str(exe), "", lambda: [str(tmp_path / "Outro.exe")])


def test_riot_client_aberto_nao_quer_dizer_jogo_aberto(tmp_path):
    cliente = tmp_path / "RiotClientServices.exe"
    assert not sistema.jogo_aberto(str(cliente), "", lambda: [str(cliente)])


def test_link_sem_pasta_nunca_esta_aberto():
    assert not sistema.jogo_aberto("steam://rungameid/730", "", lambda: ["qualquer.exe"])


def test_erro_ao_listar_processos_abre_normal(tmp_path):
    def quebra():
        raise PermissionError("acesso negado")

    assert not sistema.jogo_aberto(str(tmp_path / "a.exe"), "", quebra)


# ----------------------------------------------------- iniciar com o Windows

class Registro:
    def __init__(self, valor=None):
        self.valor = valor

    def ler(self):
        return self.valor

    def gravar(self, comando):
        self.valor = comando

    def apagar(self):
        self.valor = None


EXE = Path("C:/Jogos/callGaming.exe")


def test_ligar_grava_o_exe_atual():
    r = Registro()
    assert sistema.aplicar_inicio(True, r, EXE) is True
    assert r.valor == f'"{EXE}" --sem-navegador'
    assert sistema.inicio_ativo(r, EXE)


def test_desligar_tira_do_registro():
    r = Registro(sistema.comando_inicio(EXE))
    assert sistema.aplicar_inicio(False, r, EXE) is False
    assert r.valor is None


def test_exe_mudou_de_lugar_corrige_o_registro():
    r = Registro('"C:/Downloads/callGaming.exe" --sem-navegador')
    assert not sistema.inicio_ativo(r, EXE)
    sistema.aplicar_inicio(True, r, EXE)
    assert r.valor == sistema.comando_inicio(EXE)


def test_sem_exe_nao_mexe_no_registro():
    r = Registro("outro")
    assert sistema.aplicar_inicio(False, r, None) is False
    assert r.valor == "outro"


# ------------------------------------------------------------------ atalho

def test_atalho_passa_o_caminho_por_variavel_de_ambiente():
    chamadas = []

    def rodar(comando, **kw):
        chamadas.append((comando, kw))
        return subprocess.CompletedProcess(comando, 0, stdout="C:/Desktop/callGaming.lnk\n", stderr="")

    exe = Path("C:/Jogos/a b & $(calc).exe")
    assert sistema.criar_atalho(exe, rodar) == "C:/Desktop/callGaming.lnk"
    comando, kw = chamadas[0]
    assert str(exe) not in " ".join(comando)  # o caminho nunca entra no código do script
    assert kw["env"]["CALLGAMING_EXE"] == str(exe)


def test_atalho_com_erro():
    def rodar(comando, **kw):
        return subprocess.CompletedProcess(comando, 1, stdout="", stderr="negado")

    with pytest.raises(RuntimeError, match="negado"):
        sistema.criar_atalho(EXE, rodar)


def test_normal_ignora_maiusculas_no_windows():
    if os.name == "nt":
        assert sistema._normal("C:/A/B.exe") == sistema._normal("c:\\a\\b.EXE")
