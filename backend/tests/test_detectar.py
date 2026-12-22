import json

import pytest

from callgaming import detectar
from callgaming.detectar import JogoEncontrado, Locais


def manifesto_steam(pasta, appid, nome, flags=4):
    (pasta / "steamapps").mkdir(parents=True, exist_ok=True)
    (pasta / "steamapps" / f"appmanifest_{appid}.acf").write_text(
        f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"name"\t\t"{nome}"\n\t"StateFlags"\t\t"{flags}"\n}}\n',
        encoding="utf-8",
    )


@pytest.fixture
def steam(tmp_path):
    raiz = tmp_path / "Steam"
    outra = tmp_path / "SteamLibrary"
    manifesto_steam(raiz, 730, "Counter-Strike 2")
    manifesto_steam(raiz, 228980, "Steamworks Common Redistributables")
    manifesto_steam(raiz, 1493710, "Proton Experimental")
    manifesto_steam(raiz, 570, "Dota 2", flags=1026)  # 1024 + 2: atualizando, não instalado
    manifesto_steam(outra, 1172470, "Apex Legends")
    caminho = str(outra).replace("\\", "\\\\")
    (raiz / "steamapps" / "libraryfolders.vdf").write_text(
        f'"libraryfolders"\n{{\n\t"0"\n\t{{\n\t\t"path"\t\t"{caminho}"\n\t}}\n}}\n', encoding="utf-8")
    return raiz


def test_steam_le_todas_as_bibliotecas_e_ignora_ferramentas(steam):
    jogos = detectar.jogos_steam([steam])
    assert {j.nome: j.caminho for j in jogos} == {
        "Counter-Strike 2": "steam://rungameid/730",
        "Apex Legends": "steam://rungameid/1172470",
    }
    assert all(j.origem == "steam" and j.args == "" for j in jogos)


def test_steam_ignora_manifesto_com_appid_invalido(tmp_path):
    manifesto_steam(tmp_path, "730&x=1", "Malicioso")
    assert detectar.jogos_steam([tmp_path]) == []


def test_steam_sem_pasta_nao_quebra(tmp_path):
    assert detectar.jogos_steam([tmp_path / "nao-existe"]) == []


def item_epic(pasta, nome, **extra):
    pasta.mkdir(parents=True, exist_ok=True)
    dado = {"DisplayName": nome, "CatalogNamespace": "ns1", "CatalogItemId": "item1",
            "AppName": nome.replace(" ", ""), "AppCategories": ["public", "games", "applications"]}
    dado.update(extra)
    (pasta / f"{nome}.item").write_text(json.dumps(dado), encoding="utf-8")


def test_epic_monta_o_link_do_launcher(tmp_path):
    item_epic(tmp_path, "Fortnite", AppName="Fortnite", CatalogNamespace="fn", CatalogItemId="4fe75")
    item_epic(tmp_path, "Plugin", AppCategories=["plugins", "engines"])
    item_epic(tmp_path, "Pela Metade", bIsIncompleteInstall=True)
    item_epic(tmp_path, "Ruim", AppName="x?action=uninstall&")
    (tmp_path / "quebrado.item").write_text("{", encoding="utf-8")
    jogos = detectar.jogos_epic(tmp_path)
    assert jogos == [JogoEncontrado(
        "Fortnite",
        "com.epicgames.launcher://apps/fn%3A4fe75%3AFortnite?action=launch&silent=true",
        origem="epic",
    )]


@pytest.fixture
def riot(tmp_path):
    pasta = tmp_path / "Riot Games"
    exe = tmp_path / "Riot Client" / "RiotClientServices.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    pasta.mkdir()
    (pasta / "RiotClientInstalls.json").write_text(json.dumps({"rc_default": str(exe)}), encoding="utf-8")
    for nome in ("valorant.live", "league_of_legends.live", "league_of_legends.pbe", "Riot Client", "x.y z"):
        (pasta / "Metadata" / nome).mkdir(parents=True)
    return pasta, exe


def test_riot_um_jogo_por_produto(riot):
    pasta, exe = riot
    jogos = {j.nome: j for j in detectar.jogos_riot(pasta)}
    assert set(jogos) == {"VALORANT", "League of Legends", "League of Legends (pbe)"}
    assert jogos["VALORANT"].caminho == str(exe)
    assert jogos["VALORANT"].args == "--launch-product=valorant --launch-patchline=live"


def test_riot_sem_cliente_instalado(riot):
    pasta, exe = riot
    exe.unlink()
    assert detectar.jogos_riot(pasta) == []


def test_gog_so_aceita_exe_que_existe(tmp_path):
    exe = tmp_path / "Witcher3.exe"
    exe.write_bytes(b"")
    registro = [
        {"gameName": "The Witcher 3", "exe": str(exe), "launchParam": ""},
        {"gameName": "Sumiu", "exe": str(tmp_path / "nao.exe")},
        {"gameName": "Script", "exe": str(tmp_path / "a.bat")},
    ]
    assert detectar.jogos_gog(lambda: registro) == [JogoEncontrado("The Witcher 3", str(exe), origem="gog")]


def test_limpar_nome_tira_quebras_e_corta():
    assert detectar.limpar_nome("  Jogo\n\tLegal\x00 ") == "Jogo Legal"
    assert len(detectar.limpar_nome("a" * 200)) == 60


def test_detectar_junta_ordena_e_aguenta_erro(steam, riot, tmp_path):
    def gog_quebrado():
        raise OSError("registro indisponível")

    locais = Locais(steam=[steam], epic_manifestos=tmp_path / "sem-epic", riot=riot[0], gog=gog_quebrado)
    nomes = [j.nome for j in detectar.detectar(locais)]
    assert nomes == sorted(nomes, key=str.lower)
    assert "Counter-Strike 2" in nomes and "VALORANT" in nomes
