"""Configuração do callGaming.

- ``config.json``: o que não é segredo (jogo, contatos, mensagens...).
- ``.env``: segredos (token do bot do Discord e senha do email).

Os dois ficam na pasta de dados do usuário (``%LOCALAPPDATA%\\callGaming`` no
Windows), nunca dentro do repositório.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import re
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from callgaming.i18n import ASSUNTO_PADRAO, IDIOMAS, t
from callgaming.i18n import MENSAGENS_PADRAO as MENSAGENS_POR_IDIOMA

log = logging.getLogger("callgaming")

SEGREDO_DISCORD = "DISCORD_BOT_TOKEN"
SEGREDO_SMTP = "SMTP_SENHA"
CHAVES_SEGREDO = (SEGREDO_DISCORD, SEGREDO_SMTP)

RE_DISCORD_ID = re.compile(r"^\d{15,21}$")
RE_WHATSAPP = re.compile(r"^\d{10,15}$")
RE_EMAIL = re.compile(r"^[^@\s<>\"',;]+@[^@\s<>\"',;]+\.[^@\s<>\"',;]+$")
RE_INSTAGRAM = re.compile(r"^https://www\.instagram\.com/direct/t/[A-Za-z0-9_-]+/?$")
RE_HOST = re.compile(r"^[A-Za-z0-9.-]{1,253}$")

MENSAGENS_PADRAO = MENSAGENS_POR_IDIOMA["pt"]


def pasta_dados() -> Path:
    if os.environ.get("CALLGAMING_DATA"):
        return Path(os.environ["CALLGAMING_DATA"])
    local = os.environ.get("LOCALAPPDATA")
    return Path(local) / "callGaming" if local else Path.home() / ".callgaming"


def _sem_quebra(v: str) -> str:
    if any(c in v for c in "\r\n\x00"):
        raise ValueError(t("v_quebra_linha"))
    return v


# --------------------------------------------------------------- modelos

class Plataformas(BaseModel):
    model_config = ConfigDict(extra="ignore")
    discord: bool = True
    whatsapp: bool = True
    instagram: bool = False
    email: bool = False


class Contato(BaseModel):
    model_config = ConfigDict(extra="ignore")
    nome: str = Field("", max_length=60)
    ativo: bool = True
    discord_id: str = ""
    whatsapp: str = ""
    instagram_url: str = ""
    email: str = ""

    @field_validator("nome")
    @classmethod
    def _nome(cls, v: str) -> str:
        return _sem_quebra(v.strip())

    @field_validator("discord_id")
    @classmethod
    def _discord(cls, v: str) -> str:
        v = v.strip()
        if v and not RE_DISCORD_ID.match(v):
            raise ValueError(t("v_discord_id"))
        return v

    @field_validator("whatsapp")
    @classmethod
    def _whatsapp(cls, v: str) -> str:
        v = re.sub(r"[\s()+.-]", "", v)
        if v and not RE_WHATSAPP.match(v):
            raise ValueError(t("v_whatsapp"))
        return v

    @field_validator("instagram_url")
    @classmethod
    def _instagram(cls, v: str) -> str:
        v = v.strip()
        if not v:
            return v
        if not v.startswith("http"):
            v = "https://" + v
        v = re.sub(r"^https?://(www\.)?instagram\.com", "https://www.instagram.com", v)
        v = v.split("?")[0]
        if not RE_INSTAGRAM.match(v):
            raise ValueError(t("v_instagram"))
        return v

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip()
        if v and (len(v) > 254 or not RE_EMAIL.match(v)):
            raise ValueError(t("v_email"))
        return v


class EmailCfg(BaseModel):
    model_config = ConfigDict(extra="ignore")
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = Field(587, ge=1, le=65535)
    usuario: str = ""
    remetente_nome: str = Field("", max_length=60)
    assunto: str = Field(ASSUNTO_PADRAO["pt"], max_length=120)

    @field_validator("smtp_host")
    @classmethod
    def _host(cls, v: str) -> str:
        v = v.strip()
        if v and not RE_HOST.match(v):
            raise ValueError(t("v_smtp"))
        return v

    @field_validator("usuario")
    @classmethod
    def _usuario(cls, v: str) -> str:
        v = v.strip()
        if v and not RE_EMAIL.match(v):
            raise ValueError(t("v_seu_email"))
        return v

    @field_validator("remetente_nome", "assunto")
    @classmethod
    def _cabecalho(cls, v: str) -> str:
        return _sem_quebra(v.strip())  # evita injeção de cabeçalho no email


MAX_JOGOS_RECENTES = 10


class JogoSalvo(BaseModel):
    """Um jogo já usado antes, pra escolher de novo sem digitar o caminho."""
    model_config = ConfigDict(extra="ignore")
    nome: str = Field("", max_length=60)
    caminho: str = Field("", max_length=500)
    args: str = Field("", max_length=300)

    @field_validator("nome", "caminho", "args")
    @classmethod
    def _linha(cls, v: str) -> str:
        return _sem_quebra(v.strip())

    def chave(self) -> tuple[str, str]:
        """Mesmo lançador com argumentos diferentes (ex: Riot) são jogos diferentes."""
        return self.caminho.lower(), self.args


class JogoDetectado(JogoSalvo):
    """Jogo achado no PC pela busca automática (ver ``detectar.py``)."""
    origem: Literal["steam", "epic", "riot", "gog", "ubisoft", "battlenet", "ea"] = "steam"
    pasta: str = Field("", max_length=500)  # pasta de instalação (pra ver se já está aberto)

    @field_validator("pasta")
    @classmethod
    def _pasta(cls, v: str) -> str:
        return _sem_quebra(v.strip())


class Config(BaseModel):
    model_config = ConfigDict(extra="ignore")
    idioma: str = ""  # "" = ainda não escolhido (o painel usa o do navegador)
    jogo: str = Field("", max_length=500)
    jogo_args: str = Field("", max_length=300)
    jogo_nome: str = Field("", max_length=60)
    jogos_recentes: list[JogoSalvo] = Field(default_factory=list, max_length=50)
    # preenchidos só pelo backend (busca automática); o que vem do painel é ignorado
    jogos_detectados: list[JogoDetectado] = Field(default_factory=list, max_length=200)
    jogos_detectados_em: str = Field("", max_length=40)
    jogos_detectados_origens: list[str] = Field(default_factory=list, max_length=20)
    iniciar_com_windows: bool = False
    verificar_atualizacoes: bool = True
    plataformas: Plataformas = Plataformas()
    email: EmailCfg = EmailCfg()
    contatos: list[Contato] = Field(default_factory=list, max_length=200)
    mensagens: list[str] = Field(default_factory=lambda: list(MENSAGENS_PADRAO), max_length=100)
    intervalo_envio: int = Field(2, ge=0, le=30)
    mostrar_navegador: bool = False
    perfil_dir: str = Field("", max_length=500)
    user_agent: str = Field("", max_length=300)

    @field_validator("jogo", "jogo_args", "jogo_nome", "perfil_dir", "user_agent")
    @classmethod
    def _linha(cls, v: str) -> str:
        return _sem_quebra(v.strip())

    def lembrar_jogo(self) -> Config:
        """Põe o jogo atual no topo dos recentes (sem repetir) e corta o excesso."""
        recentes = list(self.jogos_recentes)
        if self.jogo:
            atual = JogoSalvo(nome=self.jogo_nome, caminho=self.jogo, args=self.jogo_args)
            recentes = [atual] + [j for j in recentes if j.chave() != atual.chave()]
        vistos: set[tuple[str, str]] = set()
        unicos = []
        for j in recentes:
            chave = j.chave()
            if j.caminho and chave not in vistos:
                vistos.add(chave)
                unicos.append(j)
        return self.model_copy(update={"jogos_recentes": unicos[:MAX_JOGOS_RECENTES]})

    @field_validator("idioma")
    @classmethod
    def _idioma(cls, v: str) -> str:
        v = v.strip().lower()
        if v and v not in IDIOMAS:
            raise ValueError(t("v_idioma"))
        return v

    @property
    def lingua(self) -> str:
        return self.idioma or "pt"

    def trocar_padroes(self, idioma_antigo: str) -> Config:
        """Trocou o idioma: se as mensagens e o assunto ainda são os padrão do idioma
        antigo, troca pelos do novo. O que a pessoa escreveu fica como está."""
        antigo, novo = idioma_antigo or "pt", self.lingua
        if antigo == novo:
            return self
        mudancas: dict = {}
        if tuple(self.mensagens) == MENSAGENS_POR_IDIOMA[antigo]:
            mudancas["mensagens"] = list(MENSAGENS_POR_IDIOMA[novo])
        if self.email.assunto == ASSUNTO_PADRAO[antigo]:
            mudancas["email"] = self.email.model_copy(update={"assunto": ASSUNTO_PADRAO[novo]})
        return self.model_copy(update=mudancas) if mudancas else self

    @field_validator("mensagens")
    @classmethod
    def _mensagens(cls, v: list[str]) -> list[str]:
        limpas = [m.strip() for m in v if m and m.strip()]
        if any(len(m) > 500 for m in limpas):
            raise ValueError(t("v_mensagem_longa"))
        return limpas


# ------------------------------------------------------------------- .env

def _escapar(valor: str) -> str:
    if any(c in valor for c in "\r\n\x00"):
        raise ValueError("segredo não pode ter quebra de linha")
    return valor.replace("\\", "\\\\").replace('"', '\\"')


def _desescapar(valor: str) -> str:
    saida, i = [], 0
    while i < len(valor):
        if valor[i] == "\\" and i + 1 < len(valor):
            saida.append(valor[i + 1])
            i += 2
        else:
            saida.append(valor[i])
            i += 1
    return "".join(saida)


def ler_env(caminho: Path) -> dict[str, str]:
    dados: dict[str, str] = {}
    if not caminho.exists():
        return dados
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] == '"':
            valor = _desescapar(valor[1:-1])
        elif len(valor) >= 2 and valor[0] == valor[-1] == "'":
            valor = valor[1:-1]
        dados[chave.strip()] = valor
    return dados


def escrever_env(caminho: Path, dados: dict[str, str]) -> None:
    linhas = ["# Segredos do callGaming. NÃO coloque este arquivo no git."]
    linhas += [f'{k}="{_escapar(v)}"' for k, v in sorted(dados.items()) if v]
    _gravar(caminho, "\n".join(linhas) + "\n")
    with contextlib.suppress(OSError):
        os.chmod(caminho, 0o600)


def _gravar(caminho: Path, texto: str) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    tmp = caminho.with_name(caminho.name + ".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, caminho)


# --------------------------------------------------------------- armazém

class Armazem:
    """Lê e grava a configuração e os segredos na pasta de dados."""

    def __init__(self, pasta: Path | str | None = None):
        self.pasta = Path(pasta) if pasta else pasta_dados()
        self.arq_config = self.pasta / "config.json"
        self.arq_env = self.pasta / ".env"
        self._trava = threading.RLock()

    # config ------------------------------------------------------------
    def carregar(self) -> Config:
        with self._trava:
            if not self.arq_config.exists():
                return Config()
            try:
                bruto = json.loads(self.arq_config.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                log.exception("config.json ilegível, usando padrão")
                return Config()
            self._migrar_segredos(bruto)
            try:
                return Config.model_validate(bruto)
            except ValidationError:
                log.exception("config.json inválido, guardando cópia e usando padrão")
                os.replace(self.arq_config, self.arq_config.with_suffix(".json.bak"))
                return Config()

    def salvar(self, cfg: Config) -> None:
        with self._trava:
            _gravar(self.arq_config, cfg.model_dump_json(indent=2))

    def atualizar(self, mudar: Callable[[Config], Config]) -> Config:
        """Lê, muda e grava sem outra gravação no meio (ex: busca de jogos x painel)."""
        with self._trava:
            novo = mudar(self.carregar())
            self.salvar(novo)
            return novo

    def _migrar_segredos(self, bruto: dict) -> None:
        """Versões antigas guardavam token e senha no config.json: passa pro .env."""
        antigos = {
            SEGREDO_DISCORD: (bruto.get("discord") or {}).get("bot_token", ""),
            SEGREDO_SMTP: (bruto.get("email") or {}).get("senha", ""),
        }
        if not any(antigos.values()) and "discord" not in bruto:
            return
        env = ler_env(self.arq_env)
        for chave, valor in antigos.items():
            if valor and not env.get(chave):
                env[chave] = valor
        escrever_env(self.arq_env, env)
        bruto.pop("discord", None)
        (bruto.get("email") or {}).pop("senha", None)
        _gravar(self.arq_config, json.dumps(bruto, ensure_ascii=False, indent=2))

    # segredos ------------------------------------------------------------
    def segredos(self) -> dict[str, str]:
        with self._trava:
            env = ler_env(self.arq_env)
            return {k: env.get(k, "") for k in CHAVES_SEGREDO}

    def definir_segredo(self, chave: str, valor: str | None) -> None:
        if chave not in CHAVES_SEGREDO:
            raise KeyError(chave)
        with self._trava:
            env = ler_env(self.arq_env)
            if valor:
                env[chave] = valor
            else:
                env.pop(chave, None)
            escrever_env(self.arq_env, env)
