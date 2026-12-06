"""Ponto de entrada: sobe a API em 127.0.0.1 e abre o painel no navegador."""

from __future__ import annotations

import argparse
import logging
import os
import socket
import sys
import threading
import webbrowser
from logging.handlers import RotatingFileHandler

import uvicorn

from callgaming.api import PORTA_PADRAO, criar_app
from callgaming.config import Armazem, pasta_dados


def configurar_log() -> None:
    pasta = pasta_dados()
    pasta.mkdir(parents=True, exist_ok=True)
    # no executável sem console, stdout/stderr são None e quebrariam o uvicorn
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w")  # noqa: SIM115
    arquivo = RotatingFileHandler(pasta / "callgaming.log", maxBytes=1_000_000, backupCount=2,
                                  encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[arquivo, logging.StreamHandler()],
                        format="%(asctime)s %(levelname)s %(message)s")


def porta_ocupada(porta: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", porta)) == 0


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="callgaming", description="Painel do callGaming")
    ap.add_argument("--porta", type=int, default=PORTA_PADRAO)
    ap.add_argument("--sem-navegador", action="store_true", help="não abre o navegador")
    args = ap.parse_args(argv)

    configurar_log()
    url = f"http://127.0.0.1:{args.porta}/"
    if porta_ocupada(args.porta):  # já tem um aberto: só mostra
        webbrowser.open(url)
        return

    app = criar_app(Armazem(), porta=args.porta)
    servidor = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.porta,
                                             log_config=None, log_level="warning"))
    app.state.desligar = lambda: setattr(servidor, "should_exit", True)

    if not args.sem_navegador:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    logging.getLogger("callgaming").info("painel em %s", url)
    servidor.run()


if __name__ == "__main__":
    main()
