"""Procura os jogos instalados no PC, pra escolher sem digitar caminho.

Lê só arquivos e chaves de registro que os próprios lançadores deixam no PC:

- **Steam**: ``steamapps/libraryfolders.vdf`` e ``appmanifest_*.acf`` de cada biblioteca;
- **Epic Games**: manifestos ``*.item`` em ``%PROGRAMDATA%\\Epic\\EpicGamesLauncher\\Data\\Manifests``;
- **Riot Games**: ``%PROGRAMDATA%\\Riot Games`` (Riot Client e jogos instalados);
- **GOG Galaxy**: chaves ``GOG.com\\Games`` no registro.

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


@dataclass(frozen=True)
class JogoEncontrado:
    nome: str
    caminho: str
    args: str = ""
    origem: str = ""  # steam | epic | riot | gog


@dataclass
class Locais:
    """Onde procurar. Os testes passam pastas falsas; no app vem de ``locais_padrao``."""
    steam: list[Path] = field(default_factory=list)
    epic_manifestos: Path | None = None
    riot: Path | None = None
    gog: Callable[[], Iterable[dict]] | None = None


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
                if not RE_APPID.match(appid) or not nome or appid in vistos:
                    continue
                if appid in STEAM_NAO_JOGOS or RE_STEAM_FERRAMENTA.match(nome):
                    continue
                if not flags.isdigit() or not int(flags) & 4:  # 4 = totalmente instalado
                    continue
                vistos.add(appid)
                achados.append(JogoEncontrado(nome, f"steam://rungameid/{appid}", origem="steam"))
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
        achados.append(JogoEncontrado(nome, uri, origem="epic"))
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
        achados.append(JogoEncontrado(nome, str(exe), args, origem="riot"))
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
                        for campo in ("gameName", "exe", "launchParam"):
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
        achados.append(JogoEncontrado(nome, str(exe), args, origem="gog"))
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
    )


def detectar(locais: Locais | None = None) -> list[JogoEncontrado]:
    """Todos os jogos encontrados, em ordem alfabética, sem repetir."""
    locais = locais or locais_padrao()
    buscas: list[tuple[str, Callable[[], list[JogoEncontrado]]]] = [
        ("steam", lambda: jogos_steam(locais.steam)),
        ("epic", lambda: jogos_epic(locais.epic_manifestos)),
        ("riot", lambda: jogos_riot(locais.riot)),
        ("gog", lambda: jogos_gog(locais.gog)),
    ]
    todos: list[JogoEncontrado] = []
    for origem, buscar in buscas:
        try:
            todos += buscar()
        except Exception:  # um lançador com arquivo estranho não pode travar os outros
            log.exception("falhou ao procurar jogos da %s", origem)
    unicos = {(j.caminho.lower(), j.args): j for j in todos}
    return sorted(unicos.values(), key=lambda j: j.nome.lower())[:MAX_JOGOS]
