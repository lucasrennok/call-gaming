"""API local do callGaming (FastAPI).

Proteções, já que a API mexe em credenciais e manda mensagens:
- só escuta em 127.0.0.1 (ver ``app.py``);
- só aceita o cabeçalho Host do próprio endereço (bloqueia DNS rebinding);
- recusa pedidos com Origin de outro site (bloqueia CSRF de páginas abertas);
- toda rota exige o cabeçalho ``X-Token`` gerado a cada execução, o que força
  preflight CORS (que nunca é liberado) para qualquer outra origem;
- segredos nunca voltam para o navegador, só se existem ou não (nem em erro de validação).

O idioma das mensagens de erro vem do ``Accept-Language`` que o painel manda.
"""

from __future__ import annotations

import logging
import mimetypes
import os
import secrets
import sys
import threading
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from callgaming import __version__, dados, detectar, jogo, navegador
from callgaming.config import SEGREDO_DISCORD, SEGREDO_SMTP, Armazem, Config, JogoDetectado
from callgaming.envios import enviar_discord, enviar_email, testar_discord, testar_email
from callgaming.i18n import idioma_atual, normalizar, t

log = logging.getLogger("callgaming")

PORTA_PADRAO = 8765

# No Windows o Python lê os tipos de arquivo do registro, e é comum algum programa
# ter trocado o .js para text/plain. Com "nosniff" o navegador então recusa o
# script e a página fica em branco. Os tipos do painel ficam fixos aqui.
TIPOS_WEB = {
    ".js": "text/javascript",
    ".mjs": "text/javascript",
    ".css": "text/css",
    ".html": "text/html",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".wasm": "application/wasm",
    ".png": "image/png",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
}


def fixar_tipos_web() -> None:
    for extensao, tipo in TIPOS_WEB.items():
        mimetypes.add_type(tipo, extensao)


def pasta_web() -> Path | None:
    candidatos = []
    if getattr(sys, "frozen", False):
        candidatos.append(Path(getattr(sys, "_MEIPASS", "")) / "web")
    aqui = Path(__file__).resolve().parent
    candidatos += [aqui / "web", aqui.parents[1] / "frontend" / "dist"]
    return next((p for p in candidatos if (p / "index.html").is_file()), None)


def origem_permitida(cabecalhos, hosts: set[str]) -> bool:
    """Barra pedidos vindos de outros sites (CSRF).

    ``Sec-Fetch-Site`` é preenchido pelo próprio navegador e nenhuma página consegue
    forjar: se ele diz que o pedido veio de outro site, recusa. ``Origin: null`` só
    passa quando o navegador confirma que é a mesma página (alguns navegadores mandam
    null em POST/PUT mesmo sendo da própria página); de iframe sandbox ou de outro
    site vem com ``Sec-Fetch-Site: cross-site`` e é recusado.
    """
    site = cabecalhos.get("sec-fetch-site")
    if site in ("cross-site", "same-site"):
        return False
    origem = cabecalhos.get("origin")
    if not origem:
        return True
    if origem == "null":
        return site == "same-origin"
    return urlsplit(origem).netloc in hosts


def mensagem_validacao(erro: dict) -> str:
    """Erro do pydantic -> frase no idioma do pedido, SEM repetir o valor enviado
    (o padrão do FastAPI devolve o 'input', o que vazaria um token inválido)."""
    tipo, ctx = erro.get("type", ""), erro.get("ctx") or {}
    if tipo == "value_error":
        msg = str(ctx.get("error", "")) or t("v_invalido")
    elif tipo == "string_too_long":
        msg = t("v_texto_longo", max=ctx.get("max_length"))
    elif tipo == "too_long":
        msg = t("v_lista_longa", max=ctx.get("max_length"))
    elif tipo in ("greater_than_equal", "greater_than"):
        msg = t("v_minimo", min=ctx.get("ge", ctx.get("gt")))
    elif tipo in ("less_than_equal", "less_than"):
        msg = t("v_maximo", max=ctx.get("le", ctx.get("lt")))
    elif tipo.startswith("int_") or tipo.startswith("float_"):
        msg = t("v_numero")
    else:
        msg = t("v_invalido")
    loc = [x for x in erro.get("loc", ()) if x != "body"]
    if len(loc) >= 2 and loc[0] == "contatos" and isinstance(loc[1], int):
        return t("v_contato", n=loc[1] + 1, msg=msg)
    return msg


class Segredos(BaseModel):
    """Campo ausente/None = manter; string vazia = apagar."""
    discord_bot_token: str | None = Field(None, max_length=200)
    smtp_senha: str | None = Field(None, max_length=200)


class PedidoJogar(BaseModel):
    chamar: bool = True


class PedidoApagar(BaseModel):
    confirmar: bool = False


class PedidoDesinstalar(BaseModel):
    confirmar: bool = False
    apagar_dados: bool = False


def enviar_tudo(cfg: Config, segredos: dict) -> list[dict]:
    saida: list[dict] = []
    if cfg.plataformas.discord:
        enviar_discord(cfg, segredos, saida)
    if cfg.plataformas.email:
        enviar_email(cfg, segredos, saida)
    navegador.enviar_navegador(cfg, saida)
    return saida


def _desligar_em_1s(desligar: Callable[[], None]) -> None:
    threading.Timer(1.0, desligar).start()


def criar_app(
    armazem: Armazem | None = None,
    porta: int = PORTA_PADRAO,
    hosts_extras: tuple[str, ...] = (),
    enviar: Callable[[Config, dict], list[dict]] = enviar_tudo,
    abrir_jogo: Callable[[str, str], None] = jogo.abrir_jogo,
    iniciar_login: Callable[[Config], bool] = navegador.iniciar_login,
    testar_bot: Callable[[str], str] = testar_discord,
    testar_smtp: Callable[[Config, str], None] = testar_email,
    sessao_salva: Callable[[Config], bool] = navegador.sessao_salva,
    apagar: Callable[[Path, Path | None], list[str]] = dados.apagar_dados,
    desinstalar: Callable[[bool], None] = dados.agendar_desinstalacao,
    eh_executavel: Callable[[], bool] = dados.eh_executavel,
    desligar_depois: Callable[[Callable[[], None]], None] | None = None,
    detectar_jogos: Callable[[], list[detectar.JogoEncontrado]] = detectar.detectar,
    web: Path | None | bool = True,
) -> FastAPI:
    armazem = armazem or Armazem()
    fixar_tipos_web()
    token = secrets.token_urlsafe(32)
    hosts = {f"127.0.0.1:{porta}", f"localhost:{porta}", *hosts_extras}
    if os.environ.get("CALLGAMING_DEV") == "1":  # npm run dev (Vite em 5173)
        hosts |= {"127.0.0.1:5173", "localhost:5173"}

    app = FastAPI(title="callGaming", version=__version__, docs_url=None, redoc_url=None,
                  openapi_url=None)
    app.state.token = token
    app.state.desligar = None  # preenchido por app.py
    busca_jogos = threading.Lock()

    @app.exception_handler(RequestValidationError)
    async def erro_validacao(request: Request, exc: RequestValidationError):
        mensagens = list(dict.fromkeys(mensagem_validacao(e) for e in exc.errors()))
        return JSONResponse({"erro": " · ".join(mensagens)}, status_code=422)

    @app.exception_handler(HTTPException)
    async def erro_http(request: Request, exc: HTTPException):
        return JSONResponse({"erro": str(exc.detail)}, status_code=exc.status_code)

    @app.middleware("http")
    async def protecao(request: Request, call_next):
        idioma_atual.set(normalizar(request.headers.get("accept-language")))
        if request.headers.get("host", "") not in hosts:
            return JSONResponse({"erro": t("host_nao_permitido")}, status_code=403)
        if not origem_permitida(request.headers, hosts):
            return JSONResponse({"erro": t("origem_nao_permitida")}, status_code=403)
        caminho = request.url.path
        protegida = caminho.startswith("/api/") and caminho != "/api/sessao"
        if protegida and not secrets.compare_digest(request.headers.get("x-token", ""), token):
            return JSONResponse({"erro": t("sessao_invalida")}, status_code=403)
        resposta = await call_next(request)
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        resposta.headers["X-Frame-Options"] = "DENY"
        # "no-referrer" faria alguns navegadores (Firefox) mandarem Origin: null nos POST/PUT
        resposta.headers["Referrer-Policy"] = "same-origin"
        resposta.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        )
        if caminho.startswith("/api/"):
            resposta.headers["Cache-Control"] = "no-store"
        return resposta

    def config_publica() -> dict:
        cfg = armazem.carregar()
        seg = armazem.segredos()
        return {
            "config": cfg.model_dump(),
            "segredos": {"discord_bot_token": bool(seg[SEGREDO_DISCORD]),
                         "smtp_senha": bool(seg[SEGREDO_SMTP])},
            "info": {"pasta": str(armazem.pasta), "versao": __version__,
                     "sessao_navegador": sessao_salva(cfg),
                     "executavel": eh_executavel(),
                     "caminho_exe": str(dados.caminho_executavel() or ""),
                     "login_aberto": navegador.login_aberto()},
        }

    def atualizar_jogos() -> bool:
        """Procura os jogos do PC e guarda no config. False se já tinha uma busca rodando."""
        if not busca_jogos.acquire(blocking=False):
            return False
        try:
            achados = [JogoDetectado(nome=j.nome, caminho=j.caminho, args=j.args, origem=j.origem)
                       for j in detectar_jogos()]
            quando = datetime.now(timezone.utc).isoformat(timespec="seconds")
            armazem.atualizar(lambda cfg: cfg.model_copy(
                update={"jogos_detectados": achados, "jogos_detectados_em": quando}))
            log.info("jogos encontrados no PC: %d", len(achados))
            return True
        except Exception:
            log.exception("falhou ao procurar os jogos do PC")
            return False
        finally:
            busca_jogos.release()

    app.state.atualizar_jogos = atualizar_jogos  # app.py chama ao abrir

    @app.get("/api/sessao")
    def sessao() -> dict:
        # Outro site até consegue chamar, mas não consegue LER a resposta (sem CORS),
        # e o Host/Origin acima já barram DNS rebinding e páginas de fora.
        return {"token": token}

    @app.get("/api/config")
    def ler_config() -> dict:
        return config_publica()

    @app.put("/api/config")
    def salvar_config(cfg: Config) -> dict:
        # a lista de jogos detectados é do backend: o painel pode ter uma cópia antiga
        armazem.atualizar(lambda antes: cfg.model_copy(update={
            "jogos_detectados": antes.jogos_detectados,
            "jogos_detectados_em": antes.jogos_detectados_em,
        }).lembrar_jogo().trocar_padroes(antes.idioma))
        return config_publica()

    @app.post("/api/jogos/detectar")
    def procurar_jogos() -> dict:
        if not atualizar_jogos():
            raise HTTPException(409, t("busca_jogos_falhou"))
        return config_publica()

    @app.put("/api/segredos")
    def salvar_segredos(seg: Segredos) -> dict:
        for chave, valor in ((SEGREDO_DISCORD, seg.discord_bot_token), (SEGREDO_SMTP, seg.smtp_senha)):
            if valor is None:
                continue
            valor = valor.strip()
            if chave == SEGREDO_SMTP:
                valor = valor.replace(" ", "")  # senha de app do Gmail vem com espaços
            if any(c in valor for c in "\r\n\x00"):
                raise HTTPException(422, t("segredo_invalido"))
            armazem.definir_segredo(chave, valor or None)
        return config_publica()

    @app.post("/api/enviar")
    def enviar_agora() -> dict:
        return {"resultados": enviar(armazem.carregar(), armazem.segredos())}

    @app.post("/api/jogar")
    def jogar(pedido: PedidoJogar) -> dict:
        cfg = armazem.carregar()
        resposta: dict = {"jogo": {"ok": True, "erro": ""}, "resultados": []}
        try:
            abrir_jogo(cfg.jogo, cfg.jogo_args)
        except jogo.ErroJogo as e:
            resposta["jogo"] = {"ok": False, "erro": str(e)}
        except OSError as e:
            log.exception("falhou ao abrir o jogo")
            resposta["jogo"] = {"ok": False, "erro": t("jogo_nao_abriu", erro=e)}
        if pedido.chamar:
            resposta["resultados"] = enviar(cfg, armazem.segredos())
        return resposta

    @app.post("/api/testar/discord")
    def testar_bot_discord() -> dict:
        try:
            return {"ok": True, "bot": testar_bot(armazem.segredos()[SEGREDO_DISCORD])}
        except Exception as e:
            return {"ok": False, "erro": str(e)[:300]}

    @app.post("/api/testar/email")
    def testar_conexao_email() -> dict:
        try:
            testar_smtp(armazem.carregar(), armazem.segredos()[SEGREDO_SMTP])
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "erro": str(e)[:300]}

    @app.post("/api/dados/apagar")
    def apagar_dados(pedido: PedidoApagar) -> dict:
        if not pedido.confirmar:
            raise HTTPException(422, t("falta_confirmar"))
        cfg = armazem.carregar()
        try:
            with navegador.reservar_perfil():
                apagados = apagar(armazem.pasta, Path(cfg.perfil_dir) if cfg.perfil_dir else None)
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from None
        log.info("dados apagados: %s", ", ".join(apagados) or "nada")
        return {"apagados": apagados, **config_publica()}

    @app.post("/api/desinstalar")
    def desinstalar_app(pedido: PedidoDesinstalar) -> dict:
        if not pedido.confirmar:
            raise HTTPException(422, t("falta_confirmar"))
        if not eh_executavel():
            raise HTTPException(409, t("so_no_exe"))
        try:
            with navegador.reservar_perfil():
                desinstalar(pedido.apagar_dados)
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from None
        # responde ANTES de desligar (senão o navegador vê "failed to fetch")
        if app.state.desligar:
            (desligar_depois or _desligar_em_1s)(app.state.desligar)
        return {"ok": True}

    @app.post("/api/login")
    def login() -> dict:
        if not iniciar_login(armazem.carregar()):
            raise HTTPException(409, t("login_ja_aberto"))
        return {"ok": True}

    @app.post("/api/desligar")
    def desligar() -> dict:
        if app.state.desligar:
            app.state.desligar()
        return {"ok": True}

    pasta = pasta_web() if web is True else (web or None)
    if pasta:
        indice = pasta / "index.html"
        if (pasta / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=pasta / "assets"), name="assets")

        @app.get("/{qualquer:path}", include_in_schema=False)
        def spa(qualquer: str):
            arquivo = (pasta / qualquer).resolve()
            if qualquer and arquivo.is_file() and arquivo.is_relative_to(pasta.resolve()):
                return FileResponse(arquivo)
            return FileResponse(indice)

    return app
