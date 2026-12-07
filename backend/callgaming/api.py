"""API local do callGaming (FastAPI).

Proteções, já que a API mexe em credenciais e manda mensagens:
- só escuta em 127.0.0.1 (ver ``app.py``);
- só aceita o cabeçalho Host do próprio endereço (bloqueia DNS rebinding);
- recusa pedidos com Origin de outro site (bloqueia CSRF de páginas abertas);
- toda rota exige o cabeçalho ``X-Token`` gerado a cada execução, o que força
  preflight CORS (que nunca é liberado) para qualquer outra origem;
- segredos nunca voltam para o navegador, só se existem ou não.
"""

from __future__ import annotations

import logging
import os
import secrets
import sys
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from callgaming import __version__, jogo, navegador
from callgaming.config import SEGREDO_DISCORD, SEGREDO_SMTP, Armazem, Config
from callgaming.envios import enviar_discord, enviar_email, testar_discord, testar_email

log = logging.getLogger("callgaming")

PORTA_PADRAO = 8765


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


class Segredos(BaseModel):
    """Campo ausente/None = manter; string vazia = apagar."""
    discord_bot_token: str | None = Field(None, max_length=200)
    smtp_senha: str | None = Field(None, max_length=200)


class PedidoJogar(BaseModel):
    chamar: bool = True


def enviar_tudo(cfg: Config, segredos: dict) -> list[dict]:
    saida: list[dict] = []
    if cfg.plataformas.discord:
        enviar_discord(cfg, segredos, saida)
    if cfg.plataformas.email:
        enviar_email(cfg, segredos, saida)
    navegador.enviar_navegador(cfg, saida)
    return saida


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
    web: Path | None | bool = True,
) -> FastAPI:
    armazem = armazem or Armazem()
    token = secrets.token_urlsafe(32)
    hosts = {f"127.0.0.1:{porta}", f"localhost:{porta}", *hosts_extras}
    if os.environ.get("CALLGAMING_DEV") == "1":  # npm run dev (Vite em 5173)
        hosts |= {"127.0.0.1:5173", "localhost:5173"}

    app = FastAPI(title="callGaming", version=__version__, docs_url=None, redoc_url=None,
                  openapi_url=None)
    app.state.token = token
    app.state.desligar = None  # preenchido por app.py

    @app.middleware("http")
    async def protecao(request: Request, call_next):
        if request.headers.get("host", "") not in hosts:
            return JSONResponse({"erro": "host não permitido"}, status_code=403)
        if not origem_permitida(request.headers, hosts):
            return JSONResponse({"erro": "origem não permitida"}, status_code=403)
        caminho = request.url.path
        protegida = caminho.startswith("/api/") and caminho != "/api/sessao"
        if protegida and not secrets.compare_digest(request.headers.get("x-token", ""), token):
            return JSONResponse({"erro": "sessão inválida, recarregue a página"}, status_code=403)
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
                     "login_aberto": navegador.login_aberto()},
        }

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
        armazem.salvar(cfg.lembrar_jogo())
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
                raise HTTPException(422, "segredo inválido")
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
            resposta["jogo"] = {"ok": False, "erro": f"não abriu o jogo: {e}"}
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

    @app.post("/api/login")
    def login() -> dict:
        if not iniciar_login(armazem.carregar()):
            raise HTTPException(409, "a janela de login já está aberta")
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
