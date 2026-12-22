"""Procura os jogos instalados no PC, pra escolher sem digitar caminho.

Lê só arquivos e chaves de registro que os próprios lançadores deixam no PC:

- **Steam**: ``steamapps/libraryfolders.vdf`` e ``appmanifest_*.acf`` de cada biblioteca;
- **Epic Games**: manifestos ``*.item`` em ``%PROGRAMDATA%\\Epic\\EpicGamesLauncher\\Data\\Manifests``;
- **Riot Games**: ``%PROGRAMDATA%\\Riot Games`` (Riot Client e jogos instalados);
- **GOG Galaxy**: chaves ``GOG.com\\Games`` no registro;
- **Ubisoft Connect**, **Battle.net** e **EA app**: entradas de "Programas instalados" do registro.

Nada é executado e nada sai do PC. O que vem desses arquivos é tratado como dado não
confiável: ids passam por expressão regular, nomes são limpos e caminhos são conferidos.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("callgaming")

MAX_JOGOS = 200
MAX_ARQUIVO = 1_000_000  # manifestos são pequenos; ignora qualquer coisa maior

RE_APPID = re.compile(r"^\d{1,10}$")
RE_EPIC_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
RE_RIOT_ID = re.compile(r"^[a-z0-9_]{1,40}$")
RE_UBISOFT = re.compile(r"^Uplay Install (\d{1,10})$", re.IGNORECASE)
RE_BNET_UID = re.compile(r"--uid=([a-z0-9_]{1,40})", re.IGNORECASE)

ORIGENS = ("steam", "epic", "riot", "gog", "ubisoft", "battlenet", "ea")

# Itens da Steam que aparecem como "instalados" mas não são jogos.
STEAM_NAO_JOGOS = {"228980", "1070560", "1391110", "1628350", "1493710", "1826330", "2180100"}
RE_STEAM_FERRAMENTA = re.compile(
    r"^(Proton\b|Steam Linux Runtime|Steamworks Common|SteamVR|Steam Audio)", re.IGNORECASE
)

# Pastas de metadados da Riot -> nome do jogo.
JOGOS_RIOT = {
    "league_of_legends": "League of Legends",
    "valorant": "VALORANT",
    "bacon": "Legends of Runeterra",
    "lion": "2XKO",
}

# uid do desinstalador da Blizzard -> código do link battlenet:// (abre o jogo no Battle.net)
CODIGOS_BATTLENET = {
    "prometheus": "Pro",   # Overwatch
    "wow": "WoW",          # World of Warcraft
    "hs_beta": "WTCG",     # Hearthstone
    "fenris": "Fen",       # Diablo IV
    "osi": "OSI",          # Diablo II: Resurrected
    "diablo3": "D3",       # Diablo III
    "heroes": "Hero",      # Heroes of the Storm
    "s2": "S2",            # StarCraft II
    "s1": "S1",            # StarCraft Remastered
    "w3": "W3",            # Warcraft III: Reforged
}


@dataclass(frozen=True)
class JogoEncontrado:
    nome: str
    caminho: str
    args: str = ""
    origem: str = ""  # um de ORIGENS
    pasta: str = ""   # onde o jogo está instalado (pra saber se ele já está aberto)


@dataclass
class Deteccao:
    jogos: list[JogoEncontrado] = field(default_factory=list)
    # lançadores que foram lidos sem erro: só nesses dá pra dizer que um jogo "sumiu"
    origens: list[str] = field(default_factory=list)


@dataclass
class Locais:
    """Onde procurar. Os testes passam pastas falsas; no app vem de ``locais_padrao``."""
    steam: list[Path] = field(default_factory=list)
    epic_manifestos: Path | None = None
    riot: Path | None = None
    gog: Callable[[], Iterable[dict]] | None = None
    # entradas de "Programas instalados": {"_chave", "DisplayName", "Publisher", ...}
    programas: Callable[[], Iterable[dict]] | None = None


# ----------------------------------------------------------------- utilidades

def _ler_texto(arquivo: Path) -> str | None:
    try:
        if not arquivo.is_file() or arquivo.stat().st_size > MAX_ARQUIVO:
            return None
        return arquivo.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def limpar_nome(nome: str) -> str:
    """Tira quebras e caracteres de controle e corta no tamanho que o config aceita."""
    limpo = "".join(c if c.isprintable() else " " for c in nome)
    return re.sub(r"\s+", " ", limpo).strip()[:60]


def _nome_de_pasta(nome: str) -> bool:
    """Só um nome simples de pasta, sem subir de nível nem caminho absoluto."""
    return bool(nome) and nome not in (".", "..") and not any(c in nome for c in "/\\:\x00")


def _pasta_existente(valor: object) -> str:
    if not isinstance(valor, str) or not valor.strip():
        return ""
    p = Path(valor.strip().strip('"'))
    return str(p) if p.is_absolute() and p.is_dir() else ""


def _vdf_valores(texto: str, chave: str) -> list[str]:
    """Pega os valores de ``"chave"  "valor"`` num arquivo VDF/ACF da Steam."""
    padrao = re.compile(r'"' + re.escape(chave) + r'"\s+"((?:[^"\\]|\\.)*)"', re.IGNORECASE)
    return [m.group(1).replace("\\\\", "\\").replace('\\"', '"') for m in padrao.finditer(texto)]


# --------------------------------------------------------------------- Steam

def bibliotecas_steam(raiz: Path) -> list[Path]:
    """A pasta da Steam e as outras bibliotecas listadas no libraryfolders.vdf."""
    libs = [raiz]
    texto = _ler_texto(raiz / "steamapps" / "libraryfolders.vdf") or ""
    for caminho in _vdf_valores(texto, "path"):
        p = Path(caminho)
        if p.is_absolute() and p not in libs:
            libs.append(p)
    return libs


def jogos_steam(raizes: Iterable[Path]) -> list[JogoEncontrado]:
    achados: list[JogoEncontrado] = []
    vistos: set[str] = set()
    for raiz in raizes:
        for lib in bibliotecas_steam(raiz):
            pasta = lib / "steamapps"
            try:
                manifestos = sorted(pasta.glob("appmanifest_*.acf"))
            except OSError:
                continue
            for arq in manifestos:
                texto = _ler_texto(arq)
                if not texto:
                    continue
                appid = next(iter(_vdf_valores(texto, "appid")), "")
                nome = limpar_nome(next(iter(_vdf_valores(texto, "name")), ""))
                flags = next(iter(_vdf_valores(texto, "StateFlags")), "0")
                instalado = next(iter(_vdf_valores(texto, "installdir")), "")
                if not RE_APPID.match(appid) or not nome or appid in vistos:
                    continue
                if appid in STEAM_NAO_JOGOS or RE_STEAM_FERRAMENTA.match(nome):
                    continue
                if not flags.isdigit() or not int(flags) & 4:  # 4 = totalmente instalado
                    continue
                vistos.add(appid)
                pasta_jogo = str(pasta / "common" / instalado) if _nome_de_pasta(instalado) else ""
                achados.append(JogoEncontrado(nome, f"steam://rungameid/{appid}", origem="steam",
                                              pasta=pasta_jogo))
    return achados


# ---------------------------------------------------------------- Epic Games

def jogos_epic(pasta: Path | None) -> list[JogoEncontrado]:
    if not pasta or not pasta.is_dir():
        return []
    achados: list[JogoEncontrado] = []
    vistos: set[str] = set()
    for arq in sorted(pasta.glob("*.item")):
        texto = _ler_texto(arq)
        try:
            dado = json.loads(texto) if texto else None
        except ValueError:
            continue
        if not isinstance(dado, dict) or dado.get("bIsIncompleteInstall"):
            continue
        categorias = dado.get("AppCategories") or []
        if isinstance(categorias, list) and categorias and "games" not in categorias:
            continue  # plugins, assets da Unreal etc.
        ns, item, app = (str(dado.get(k, "")) for k in ("CatalogNamespace", "CatalogItemId", "AppName"))
        nome = limpar_nome(str(dado.get("DisplayName", "")))
        if not nome or not all(RE_EPIC_ID.match(x) for x in (ns, item, app)) or app in vistos:
            continue
        vistos.add(app)
        uri = f"com.epicgames.launcher://apps/{ns}%3A{item}%3A{app}?action=launch&silent=true"
        pasta_jogo = _pasta_existente(dado.get("InstallLocation"))
        achados.append(JogoEncontrado(nome, uri, origem="epic", pasta=pasta_jogo))
    return achados


# --------------------------------------------------------------- Riot Games

def cliente_riot(pasta: Path) -> Path | None:
    """Caminho do RiotClientServices.exe, lido do RiotClientInstalls.json."""
    texto = _ler_texto(pasta / "RiotClientInstalls.json")
    try:
        dado = json.loads(texto) if texto else {}
    except ValueError:
        return None
    if not isinstance(dado, dict):
        return None
    for chave in ("rc_default", "rc_live", "rc_beta"):
        valor = dado.get(chave)
        if isinstance(valor, str) and valor:
            exe = Path(valor)
            if exe.name.lower() == "riotclientservices.exe" and exe.is_file():
                return exe
    return None


def _pasta_riot(sub: Path) -> str:
    """A pasta do jogo vem no product_settings.yaml (product_install_full_path)."""
    for arq in sub.glob("*.product_settings.yaml"):
        texto = _ler_texto(arq) or ""
        m = re.search(r'^product_install_full_path:\s*"?([^"\r\n]+)"?\s*$', texto, re.MULTILINE)
        if m:
            return _pasta_existente(m.group(1))
    return ""


def jogos_riot(pasta: Path | None) -> list[JogoEncontrado]:
    if not pasta or not pasta.is_dir():
        return []
    exe = cliente_riot(pasta)
    metadados = pasta / "Metadata"
    if not exe or not metadados.is_dir():
        return []
    achados: list[JogoEncontrado] = []
    for sub in sorted(metadados.iterdir()):
        produto, _, patchline = sub.name.partition(".")
        if not sub.is_dir() or produto not in JOGOS_RIOT or not RE_RIOT_ID.match(patchline or ""):
            continue
        args = f"--launch-product={produto} --launch-patchline={patchline}"
        nome = JOGOS_RIOT[produto] + ("" if patchline == "live" else f" ({patchline})")
        achados.append(JogoEncontrado(nome, str(exe), args, origem="riot", pasta=_pasta_riot(sub)))
    return achados


# --------------------------------------------------------------------- GOG

def _registro_gog() -> Iterable[dict]:  # pragma: no cover - só existe no Windows
    if sys.platform != "win32":
        return []
    import winreg

    saida: list[dict] = []
    for base in (r"SOFTWARE\WOW6432Node\GOG.com\Games", r"SOFTWARE\GOG.com\Games"):
        try:
            chave = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base)
        except OSError:
            continue
        with chave:
            i = 0
            while True:
                try:
                    nome_sub = winreg.EnumKey(chave, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(chave, nome_sub) as sub:
                        item = {}
                        for campo in ("gameName", "exe", "launchParam", "path"):
                            try:
                                item[campo] = str(winreg.QueryValueEx(sub, campo)[0])
                            except OSError:
                                item[campo] = ""
                        saida.append(item)
                except OSError:
                    continue
        if saida:
            break
    return saida


def jogos_gog(ler: Callable[[], Iterable[dict]] | None) -> list[JogoEncontrado]:
    if not ler:
        return []
    achados: list[JogoEncontrado] = []
    for item in ler():
        nome = limpar_nome(str(item.get("gameName", "")))
        exe = Path(str(item.get("exe", "")))
        if not nome or exe.suffix.lower() != ".exe" or not exe.is_file():
            continue
        args = str(item.get("launchParam", "")).strip()
        args = "" if any(c in args for c in "\r\n\x00") else args[:300]
        pasta = _pasta_existente(item.get("path")) or str(exe.parent)
        achados.append(JogoEncontrado(nome, str(exe), args, origem="gog", pasta=pasta))
    return achados


# ------------------------------------------- Ubisoft, Battle.net e EA app

def _programas_instalados() -> Iterable[dict]:  # pragma: no cover - só existe no Windows
    """Entradas de "Programas instalados" (chaves Uninstall do registro)."""
    if sys.platform != "win32":
        return []
    import winreg

    campos = ("DisplayName", "Publisher", "InstallLocation", "DisplayIcon", "UninstallString")
    bases = (
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
    )
    saida: list[dict] = []
    for raiz, base in bases:
        try:
            chave = winreg.OpenKey(raiz, base)
        except OSError:
            continue
        with chave:
            i = 0
            while len(saida) < 5000:
                try:
                    nome_sub = winreg.EnumKey(chave, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(chave, nome_sub) as sub:
                        item = {"_chave": nome_sub}
                        for campo in campos:
                            try:
                                item[campo] = str(winreg.QueryValueEx(sub, campo)[0])
                            except OSError:
                                item[campo] = ""
                        saida.append(item)
                except OSError:
                    continue
    return saida


def jogos_ubisoft(programas: Iterable[dict]) -> list[JogoEncontrado]:
    """O Ubisoft Connect registra cada jogo como "Uplay Install <id>"."""
    achados = []
    for item in programas:
        m = RE_UBISOFT.match(str(item.get("_chave", "")))
        nome = limpar_nome(str(item.get("DisplayName", "")))
        if m and nome:
            achados.append(JogoEncontrado(nome, f"uplay://launch/{m.group(1)}/0", origem="ubisoft",
                                          pasta=_pasta_existente(item.get("InstallLocation"))))
    return achados


def jogos_battlenet(programas: Iterable[dict]) -> list[JogoEncontrado]:
    """Jogos da Blizzard: o desinstalador traz um --uid que vira o código do link."""
    achados = []
    for item in programas:
        if "blizzard" not in str(item.get("Publisher", "")).lower():
            continue
        m = RE_BNET_UID.search(str(item.get("UninstallString", "")))
        codigo = CODIGOS_BATTLENET.get(m.group(1).lower()) if m else None
        nome = limpar_nome(str(item.get("DisplayName", "")))
        if codigo and nome:
            achados.append(JogoEncontrado(nome, f"battlenet://{codigo}", origem="battlenet",
                                          pasta=_pasta_existente(item.get("InstallLocation"))))
    return achados


NAO_JOGOS_EA = re.compile(r"^(EA app|EA Desktop|Origin)\b", re.IGNORECASE)


def jogos_ea(programas: Iterable[dict]) -> list[JogoEncontrado]:
    """Jogos da EA: abre o .exe do jogo (o próprio jogo chama o EA app)."""
    achados = []
    for item in programas:
        if "electronic arts" not in str(item.get("Publisher", "")).lower():
            continue
        nome = limpar_nome(str(item.get("DisplayName", "")))
        pasta = _pasta_existente(item.get("InstallLocation"))
        icone = str(item.get("DisplayIcon", "")).split(",")[0].strip().strip('"')
        exe = Path(icone) if icone else None
        if not nome or NAO_JOGOS_EA.match(nome) or not pasta or not exe:
            continue
        dentro = exe.resolve().is_relative_to(Path(pasta).resolve())
        if exe.suffix.lower() != ".exe" or not exe.is_file() or not dentro:
            continue  # o ícone tem que ser um .exe de dentro da pasta do jogo
        achados.append(JogoEncontrado(nome, str(exe), origem="ea", pasta=pasta))
    return achados


# ------------------------------------------------------------------- geral

def _caminho_steam_registro() -> Path | None:  # pragma: no cover - só existe no Windows
    if sys.platform != "win32":
        return None
    import winreg

    for raiz, sub, valor in (
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
    ):
        try:
            with winreg.OpenKey(raiz, sub) as chave:
                return Path(str(winreg.QueryValueEx(chave, valor)[0]))
        except OSError:
            continue
    return None


def locais_padrao() -> Locais:
    programdata = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData"))
    steam = [p for p in (
        _caminho_steam_registro(),
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Steam",
        Path.home() / ".steam" / "steam",
        Path.home() / ".local" / "share" / "Steam",
    ) if p and p.is_dir()]
    unicos = list(dict.fromkeys(p.resolve() for p in steam))
    return Locais(
        steam=unicos,
        epic_manifestos=programdata / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests",
        riot=programdata / "Riot Games",
        gog=_registro_gog,
        programas=_programas_instalados,
    )


def detectar(locais: Locais | None = None) -> Deteccao:
    """Todos os jogos encontrados, em ordem alfabética, sem repetir."""
    locais = locais or locais_padrao()
    programas: list[dict] | None = None

    def lista_programas() -> list[dict]:
        nonlocal programas
        if programas is None:
            programas = list(locais.programas()) if locais.programas else []
        return programas

    buscas: list[tuple[str, Callable[[], list[JogoEncontrado]]]] = [
        ("steam", lambda: jogos_steam(locais.steam)),
        ("epic", lambda: jogos_epic(locais.epic_manifestos)),
        ("riot", lambda: jogos_riot(locais.riot)),
        ("gog", lambda: jogos_gog(locais.gog)),
        ("ubisoft", lambda: jogos_ubisoft(lista_programas())),
        ("battlenet", lambda: jogos_battlenet(lista_programas())),
        ("ea", lambda: jogos_ea(lista_programas())),
    ]
    todos: list[JogoEncontrado] = []
    origens: list[str] = []
    for origem, buscar in buscas:
        try:
            todos += buscar()
            origens.append(origem)
        except Exception:  # um lançador com arquivo estranho não pode travar os outros
            log.exception("falhou ao procurar jogos da %s", origem)
    unicos = {(j.caminho.lower(), j.args): j for j in todos}
    jogos = sorted(unicos.values(), key=lambda j: j.nome.lower())[:MAX_JOGOS]
    return Deteccao(jogos, origens)
