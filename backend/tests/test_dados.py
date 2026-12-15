"""Apagar todos os dados e desinstalar."""

import logging
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from callgaming import dados, navegador
from callgaming.api import criar_app
from callgaming.config import SEGREDO_DISCORD


def encher(pasta):
    """Simula a pasta de dados de quem já usou o app."""
    (pasta / "perfil_navegador" / "Default").mkdir(parents=True)
    (pasta / "perfil_navegador" / "Default" / "Cookies").write_text("sessao do whatsapp")
    (pasta / dados.PASTA_CHROMIUM / "chromium-1").mkdir(parents=True)
    (pasta / "config.json").write_text("{}")
    (pasta / ".env").write_text('DISCORD_BOT_TOKEN="x"')
    (pasta / "config.json.bak").write_text("{}")
    (pasta / "callgaming.log").write_text("log")
    (pasta / "callgaming.log.1").write_text("log antigo")


# ----------------------------------------------------------- apagar_dados

def test_apaga_tudo_menos_o_chromium(tmp_path):
    encher(tmp_path)
    apagados = dados.apagar_dados(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == [dados.PASTA_CHROMIUM]
    assert ".env" in apagados and "perfil_navegador" in apagados


def test_apaga_mesmo_com_o_log_aberto(tmp_path):
    """No Windows arquivo aberto não pode ser apagado: o log é fechado antes e reaberto."""
    encher(tmp_path)
    dados.abrir_log(tmp_path)
    try:
        logging.getLogger("callgaming").info("antes")
        dados.apagar_dados(tmp_path)
        logging.getLogger("callgaming").warning("depois de apagar")
        assert "depois de apagar" in (tmp_path / dados.ARQUIVO_LOG).read_text()
        assert "antes" not in (tmp_path / dados.ARQUIVO_LOG).read_text()
    finally:
        dados.fechar_log(tmp_path)


def test_perfil_personalizado_so_e_apagado_se_for_perfil_do_chromium(tmp_path):
    pasta = tmp_path / "dados"
    pasta.mkdir()
    perfil = tmp_path / "meu_perfil"
    perfil.mkdir()
    (perfil / "Local State").write_text("{}")
    dados.apagar_dados(pasta, perfil)
    assert not perfil.exists()

    qualquer = tmp_path / "Documentos"
    qualquer.mkdir()
    (qualquer / "importante.txt").write_text("não apagar")
    dados.apagar_dados(pasta, qualquer)
    assert (qualquer / "importante.txt").exists()


def test_pasta_que_nao_existe(tmp_path):
    assert dados.apagar_dados(tmp_path / "nada") == []


# ------------------------------------------------------------------- API

@pytest.fixture
def chamadas():
    return {"desinstalar": []}


@pytest.fixture
def cliente_dados(armazem, falsos, chamadas):
    def desinstalar(apagar):
        chamadas["desinstalar"].append(apagar)

    app = criar_app(armazem, web=False, enviar=falsos.enviar, desinstalar=desinstalar,
                    eh_executavel=lambda: True, desligar_depois=lambda desligar: desligar())
    app.state.desligar = lambda: chamadas.setdefault("desligou", True)
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    c.headers["X-Token"] = c.get("/api/sessao").json()["token"]
    return c


def test_rota_apagar_exige_confirmacao(cliente, armazem):
    armazem.definir_segredo(SEGREDO_DISCORD, "T")
    r = cliente.post("/api/dados/apagar", json={})
    assert r.status_code == 422
    assert armazem.segredos()[SEGREDO_DISCORD] == "T"


def test_rota_apagar_limpa_e_volta_ao_padrao(cliente, armazem):
    cfg = cliente.get("/api/config").json()["config"]
    cfg["contatos"] = [{"nome": "Amigo", "email": "a@b.com"}]
    cliente.put("/api/config", json=cfg)
    cliente.put("/api/segredos", json={"discord_bot_token": "T", "smtp_senha": "S"})

    r = cliente.post("/api/dados/apagar", json={"confirmar": True})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["config"]["contatos"] == []
    assert corpo["segredos"] == {"discord_bot_token": False, "smtp_senha": False}
    assert not armazem.arq_env.exists() and not armazem.arq_config.exists()


def test_nao_apaga_com_login_aberto(cliente, armazem):
    armazem.definir_segredo(SEGREDO_DISCORD, "T")
    navegador._login_aberto.set()
    try:
        r = cliente.post("/api/dados/apagar", json={"confirmar": True}, headers={"Accept-Language": "en"})
        assert r.status_code == 409 and "login window" in r.json()["erro"]
    finally:
        navegador._login_aberto.clear()
    assert armazem.segredos()[SEGREDO_DISCORD] == "T"


def test_desinstalar_so_no_exe(cliente, armazem):
    r = cliente.post("/api/desinstalar", json={"confirmar": True})
    assert r.status_code == 409 and "só funciona no .exe" in r.json()["erro"]


@pytest.mark.parametrize("apagar", [True, False])
def test_desinstalar_no_exe(cliente_dados, chamadas, apagar):
    r = cliente_dados.post("/api/desinstalar", json={"confirmar": True, "apagar_dados": apagar})
    assert r.status_code == 200
    assert chamadas["desinstalar"] == [apagar]
    assert chamadas["desligou"] is True


def test_desinstalar_exige_confirmacao(cliente_dados, chamadas):
    assert cliente_dados.post("/api/desinstalar", json={"apagar_dados": True}).status_code == 422
    assert chamadas["desinstalar"] == []


def test_info_diz_se_e_executavel(cliente, cliente_dados):
    assert cliente.get("/api/config").json()["info"]["executavel"] is False
    assert cliente_dados.get("/api/config").json()["info"]["executavel"] is True


# ---------------------------------------------------------- desinstalação

def test_chromium_do_exe_fica_na_pasta_de_dados(monkeypatch, pasta_isolada):
    monkeypatch.delenv("PLAYWRIGHT_BROWSERS_PATH", raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    dados.configurar_chromium()
    assert os.environ["PLAYWRIGHT_BROWSERS_PATH"] == str(pasta_isolada / dados.PASTA_CHROMIUM)


def test_no_codigo_o_chromium_fica_no_lugar_padrao(monkeypatch):
    monkeypatch.delenv("PLAYWRIGHT_BROWSERS_PATH", raising=False)
    monkeypatch.delattr(sys, "frozen", raising=False)
    dados.configurar_chromium()
    assert "PLAYWRIGHT_BROWSERS_PATH" not in os.environ


def test_caminhos_nunca_viram_codigo_no_powershell(tmp_path):
    exe = tmp_path / "call $(Remove-Item C:\\) & x" / "callGaming.exe"
    comando, ambiente, script = dados.comando_desinstalar(exe, tmp_path / "dados", [123, 456], tmp_path)
    assert comando[-2:] == ["-File", str(script)]
    assert not any("Remove-Item C" in parte or "callGaming.exe" in parte for parte in comando)
    assert "Remove-Item C" not in script.read_text(encoding="utf-8-sig")
    assert ambiente["CALLGAMING_EXE"] == str(exe)
    assert ambiente["CALLGAMING_DADOS"] == str(tmp_path / "dados")
    assert ambiente["CALLGAMING_PIDS"] == "123,456"
    assert "-EncodedCommand" not in comando  # padrão que antivírus costumam bloquear


def test_desinstalacao_simples_nao_passa_a_pasta_de_dados(tmp_path):
    _, ambiente, _ = dados.comando_desinstalar(tmp_path / "callGaming.exe", None, [1], tmp_path)
    assert ambiente["CALLGAMING_DADOS"] == ""


def test_no_exe_espera_tambem_o_lancador(monkeypatch):
    """O .exe de arquivo único é o lançador (que segura o arquivo) + o Python dentro dele."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert dados.processos_do_app() == [os.getpid(), os.getppid()]
    monkeypatch.delattr(sys, "frozen")
    assert dados.processos_do_app() == [os.getpid()]


def test_desinstalar_responde_antes_de_desligar(armazem):
    ordem = []
    app = criar_app(armazem, web=False, desinstalar=lambda apagar: ordem.append("agendou"),
                    eh_executavel=lambda: True,
                    desligar_depois=lambda desligar: ordem.append("desligar agendado"))
    app.state.desligar = lambda: ordem.append("desligou agora")
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    c.headers["X-Token"] = c.get("/api/sessao").json()["token"]
    assert c.post("/api/desinstalar", json={"confirmar": True}).json() == {"ok": True}
    assert ordem == ["agendou", "desligar agendado"]  # não desligou no meio da resposta


@pytest.mark.skipif(os.name != "nt", reason="o script de desinstalação é PowerShell (roda no CI Windows)")
@pytest.mark.parametrize("completa", [True, False])
def test_script_de_desinstalacao_de_verdade(tmp_path, completa):
    exe = tmp_path / "pasta com espaço & $x" / "callGaming.exe"
    exe.parent.mkdir()
    exe.write_bytes(b"MZ")
    pasta = tmp_path / "dados"
    pasta.mkdir()
    encher(pasta)
    # dois processos "do app" ainda abertos (como o lançador + o Python do .exe)
    app1 = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(2)"])
    app2 = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3)"])
    comando, ambiente, script = dados.comando_desinstalar(
        exe, pasta if completa else None, [app1.pid, app2.pid], tmp_path)
    subprocess.run(comando, env=ambiente, timeout=120, check=True)
    app1.wait()
    app2.wait()
    assert not exe.exists()
    assert pasta.exists() is (not completa)
    assert not script.exists()  # o script se apaga
    assert not (tmp_path / dados.RELATORIO_DESINSTALAR).exists()  # sem falhas, sem relatório


@pytest.mark.skipif(os.name != "nt", reason="o script de desinstalação é PowerShell (roda no CI Windows)")
def test_script_deixa_relatorio_quando_nao_consegue_apagar(tmp_path):
    exe = tmp_path / "callGaming.exe"
    exe.write_bytes(b"MZ")
    segura = open(exe, "rb")  # noqa: SIM115 - arquivo aberto: o Windows não deixa apagar
    try:
        comando, ambiente, _ = dados.comando_desinstalar(exe, None, [], tmp_path)
        ambiente["CALLGAMING_TENTATIVAS"] = "4"
        subprocess.run(comando, env=ambiente, timeout=180, check=True)
    finally:
        segura.close()
    relatorio = tmp_path / dados.RELATORIO_DESINSTALAR
    assert relatorio.exists() and "callGaming.exe" in relatorio.read_text(encoding="utf-8-sig")


# --------------------------------------------- lançamento do script (o que falhava no .exe)

def test_script_que_morre_na_hora_vai_pro_log(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="callgaming")
    comando = [sys.executable, "-c", "print('erro de proposito'); raise SystemExit(3)"]
    dados.lancar_script(comando, dict(os.environ), tmp_path / "saida.txt", espera=1.5)
    assert "terminou na hora (código 3)" in caplog.text
    assert "erro de proposito" in caplog.text


def test_script_rodando_fica_registrado(tmp_path, caplog):
    caplog.set_level(logging.INFO, logger="callgaming")
    comando = [sys.executable, "-c", "import time; time.sleep(3)"]
    processo = dados.lancar_script(comando, dict(os.environ), tmp_path / "saida.txt", espera=0.5)
    assert "script de desinstalação rodando" in caplog.text
    processo.wait()


@pytest.mark.skipif(os.name != "nt", reason="o script de desinstalação é PowerShell (roda no CI Windows)")
def test_script_lancado_por_um_app_que_fecha_logo_em_seguida(tmp_path):
    """Imita o .exe: um processo lança o script do mesmo jeito que o app e fecha na hora."""
    exe = tmp_path / "callGaming.exe"
    exe.write_bytes(b"MZ")
    pasta = tmp_path / "dados"
    pasta.mkdir()
    encher(pasta)
    raiz = str(Path(__file__).resolve().parents[1])
    app = (
        "import sys, os; sys.path.insert(0, sys.argv[1])\n"
        "from pathlib import Path\n"
        "from callgaming import dados\n"
        "temp = Path(sys.argv[2])\n"
        "c, a, s = dados.comando_desinstalar(Path(sys.argv[3]), Path(sys.argv[4]), [os.getpid()], temp)\n"
        "dados.lancar_script(c, a, s.with_suffix('.saida.txt'), espera=0.5)\n"
    )
    subprocess.run([sys.executable, "-c", app, raiz, str(tmp_path), str(exe), str(pasta)],
                   check=True, timeout=60)
    for _ in range(120):
        if not exe.exists() and not pasta.exists():
            break
        time.sleep(0.5)
    registro = tmp_path / dados.RELATORIO_DESINSTALAR
    detalhe = registro.read_text(encoding="utf-8-sig") if registro.exists() else "sem registro"
    saidas = [p.read_text(errors="replace") for p in tmp_path.glob("*.saida.txt")]
    assert not exe.exists(), f"registro: {detalhe} | saída: {saidas}"
    assert not pasta.exists(), f"registro: {detalhe} | saída: {saidas}"


def test_saida_em_outra_codificacao(tmp_path):
    arquivo = tmp_path / "saida.txt"
    arquivo.write_bytes("propósito".encode("cp1252"))
    assert dados._ler_saida(arquivo).startswith("prop")


def test_nao_usa_detached_process():
    """DETACHED_PROCESS deixa o powershell.exe sem console, e ele fecha na hora sem fazer nada."""
    assert not hasattr(dados, "DETACHED_PROCESS")
    assert "-WindowStyle" not in dados.comando_desinstalar(Path("x.exe"), None, [], None)[0]
