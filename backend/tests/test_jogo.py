import pytest

from callgaming import jogo


def test_vazio():
    with pytest.raises(jogo.ErroJogo, match="configure"):
        jogo.resolver("  ")


@pytest.mark.parametrize("uri", ["steam://rungameid/730", "com.epicgames.launcher://apps/x?action=launch"])
def test_uris_permitidas(uri):
    assert jogo.resolver(uri) == ("uri", uri)


@pytest.mark.parametrize("uri", ["http://evil.com/x.exe", "file:///etc/passwd", "ms-settings://x"])
def test_outras_uris_bloqueadas(uri):
    with pytest.raises(jogo.ErroJogo):
        jogo.resolver(uri)


def test_exe(tmp_path):
    exe = tmp_path / "Jogo.exe"
    exe.write_text("")
    assert jogo.resolver(f'"{exe}"') == ("arquivo", exe)


def test_extensao_nao_permitida(tmp_path):
    script = tmp_path / "x.bat"
    script.write_text("")
    with pytest.raises(jogo.ErroJogo, match=".exe"):
        jogo.resolver(str(script))


def test_pasta_do_riot(tmp_path):
    (tmp_path / "RiotClientServices.exe").write_text("")
    assert jogo.resolver(str(tmp_path)) == ("arquivo", tmp_path / "RiotClientServices.exe")


def test_pasta_sem_lancador(tmp_path):
    with pytest.raises(jogo.ErroJogo, match="lançador"):
        jogo.resolver(str(tmp_path))


def test_abre_exe_com_argumentos(tmp_path, monkeypatch):
    exe = tmp_path / "Jogo.exe"
    exe.write_text("")
    chamadas = []
    monkeypatch.setattr(jogo.subprocess, "Popen", lambda cmd, **kw: chamadas.append((cmd, kw)))
    jogo.abrir_jogo(str(exe), "--launch-product=valorant --x")
    assert chamadas[0][0] == [str(exe), "--launch-product=valorant", "--x"]
    assert chamadas[0][1]["cwd"] == str(tmp_path)


@pytest.mark.parametrize("caminho,apelido,nome", [
    ("C:\\Games\\Valorant.exe", "", "Valorant"),
    ("C:\\Riot Games\\Riot Client", "", "Riot Client"),
    ("C:\\Riot Games\\Riot Client", "Valorant", "Valorant"),
    ('"C:\\Jogos\\Minecraft.lnk"', "", "Minecraft"),
    ("steam://rungameid/730", "", "Steam"),
    ("", "", ""),
])
def test_nome_amigavel(caminho, apelido, nome):
    assert jogo.nome_amigavel(caminho, apelido) == nome
