"""Onde o app guarda as coisas, como apagar tudo e como se desinstalar.

Tudo que o callGaming cria fica na pasta de dados (``%LOCALAPPDATA%\\callGaming``):

- ``config.json``: jogo, contatos, mensagens...
- ``.env``: token do bot e senha do email
- ``perfil_navegador/``: sessão do WhatsApp/Instagram (cookies, histórico, cache)
- ``callgaming.log``: registro de erros
- ``navegador-chromium/``: o Chromium baixado pelo .exe (no modo código fica no
  lugar padrão do Playwright, compartilhado com outros programas)
"""

from __future__ import annotations

import locale
import logging
import os
import shutil
import subprocess  # nosec B404 - só para o .exe se apagar depois de fechar
import sys
import tempfile
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

from callgaming.config import pasta_dados

log = logging.getLogger("callgaming")

PASTA_CHROMIUM = "navegador-chromium"
ARQUIVO_LOG = "callgaming.log"


def eh_executavel() -> bool:
    return bool(getattr(sys, "frozen", False))


def caminho_executavel() -> Path | None:
    return Path(sys.executable).resolve() if eh_executavel() else None


def configurar_chromium() -> None:
    """No .exe, o Chromium vai pra dentro da pasta de dados, assim a desinstalação
    completa leva ele junto (em vez de deixar ~300 MB perdidos no PC)."""
    if eh_executavel():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(pasta_dados() / PASTA_CHROMIUM))


# --------------------------------------------------------------------- log

def abrir_log(pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = RotatingFileHandler(pasta / ARQUIVO_LOG, maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    arquivo.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logging.getLogger().addHandler(arquivo)


def fechar_log(pasta: Path) -> bool:
    """Fecha o arquivo de log que está dentro da pasta (no Windows, arquivo aberto
    não pode ser apagado). Retorna se havia um aberto."""
    raiz = logging.getLogger()
    havia = False
    for h in list(raiz.handlers):
        nome = getattr(h, "baseFilename", None)
        if nome and Path(nome).resolve().parent == pasta.resolve():
            raiz.removeHandler(h)
            h.close()
            havia = True
    return havia


# ------------------------------------------------------------ apagar dados

def eh_perfil_chromium(pasta: Path) -> bool:
    """Só apaga uma pasta de perfil escolhida pela pessoa se ela parecer mesmo um
    perfil do Chromium (evita apagar uma pasta qualquer por engano)."""
    return pasta.is_dir() and (pasta / "Local State").is_file()


def _remover(item: Path) -> None:
    if item.is_dir() and not item.is_symlink():
        shutil.rmtree(item)
    else:
        item.unlink(missing_ok=True)


def apagar_dados(pasta: Path, perfil_extra: Path | None = None) -> list[str]:
    """Apaga config, segredos, sessão do navegador, logs e temporários.

    Mantém só o Chromium baixado (é programa, não dado seu). Retorna o que apagou.
    """
    apagados: list[str] = []
    reabrir = fechar_log(pasta)
    try:
        if pasta.is_dir():
            for item in sorted(pasta.iterdir()):
                if item.name == PASTA_CHROMIUM:
                    continue
                _remover(item)
                apagados.append(item.name)
        fora_da_pasta = perfil_extra and perfil_extra.resolve() != (pasta / "perfil_navegador").resolve()
        if fora_da_pasta and eh_perfil_chromium(perfil_extra):
            _remover(perfil_extra)
            apagados.append(str(perfil_extra))
    finally:
        if reabrir:
            abrir_log(pasta)
    return apagados


# ------------------------------------------------------------- desinstalar

# Roda escondido depois que o app fecha. Detalhes que importam no Windows:
# - o .exe de arquivo único são DOIS processos (o lançador do PyInstaller, que
#   segura o arquivo .exe, e o Python dentro dele): espera os dois saírem;
# - os caminhos chegam por variáveis de ambiente, que o script só LÊ: um caminho
#   com espaço, aspas, "&" ou "$" nunca vira código;
# - roda de um arquivo .ps1 temporário (que se apaga no fim) em vez de
#   "-EncodedCommand", que antivírus costumam bloquear;
# - registra cada etapa em %TEMP%\callgaming-desinstalar.txt; se tudo der certo, apaga o
#   registro, senão ele fica lá com o motivo.
SCRIPT_DESINSTALAR = r"""
$ErrorActionPreference = 'SilentlyContinue'
$relatorio = $env:CALLGAMING_RELATORIO
function Anotar($texto) {
    (Get-Date -Format 'HH:mm:ss.fff') + ' ' + $texto | Out-File -LiteralPath $relatorio -Append -Encoding utf8
}
Remove-Item -LiteralPath $relatorio -Force
Anotar ('inicio; processos=' + $env:CALLGAMING_PIDS)
Anotar ('exe=' + $env:CALLGAMING_EXE + '; dados=' + $env:CALLGAMING_DADOS)
foreach ($processo in ($env:CALLGAMING_PIDS -split ',')) {
    if (-not $processo) { continue }
    $p = Get-Process -Id ([int]$processo)
    if ($p) {
        Anotar ('esperando processo ' + $processo + ' (' + $p.ProcessName + ')')
        Wait-Process -Id ([int]$processo) -Timeout 60
        if (Get-Process -Id ([int]$processo)) {
            Anotar ('processo ' + $processo + ' continua aberto depois de 60 s')
        } else {
            Anotar ('processo ' + $processo + ' fechou')
        }
    } else {
        Anotar ('processo ' + $processo + ' ja tinha fechado')
    }
}
$falhas = 0
foreach ($alvo in @($env:CALLGAMING_EXE, $env:CALLGAMING_DADOS)) {
    if (-not $alvo) { continue }
    $apagado = $false
    $motivo = ''
    $tentativas = 120
    if ($env:CALLGAMING_TENTATIVAS) { $tentativas = [int]$env:CALLGAMING_TENTATIVAS }
    for ($i = 0; $i -lt $tentativas; $i++) {
        if (-not (Test-Path -LiteralPath $alvo)) { $apagado = $true; break }
        try {
            Remove-Item -LiteralPath $alvo -Recurse -Force -ErrorAction Stop
        } catch {
            if ($motivo -ne $_.Exception.Message) { Anotar ('tentativa ' + $i + ': ' + $_.Exception.Message) }
            $motivo = $_.Exception.Message
            Start-Sleep -Milliseconds 500
        }
    }
    if ($apagado) { Anotar ('apagado: ' + $alvo) }
    else { Anotar ('NAO APAGOU: ' + $alvo + ' -> ' + $motivo); $falhas++ }
}
Anotar ('fim; falhas=' + $falhas)
if ($falhas -eq 0) { Remove-Item -LiteralPath $relatorio -Force }
Remove-Item -LiteralPath $PSCommandPath -Force
"""

RELATORIO_DESINSTALAR = "callgaming-desinstalar.txt"


def processos_do_app() -> list[int]:
    """O processo atual e, no .exe de arquivo único, o lançador que segura o .exe."""
    processos = [os.getpid()]
    if eh_executavel():
        processos.append(os.getppid())
    return processos


def comando_desinstalar(exe: Path, dados: Path | None, processos: list[int],
                        pasta_temp: Path | None = None) -> tuple[list[str], dict[str, str], Path]:
    """Grava o script num .ps1 temporário e devolve (comando, ambiente, script)."""
    temp = Path(pasta_temp or tempfile.gettempdir())
    descritor, nome = tempfile.mkstemp(prefix="callgaming-desinstalar-", suffix=".ps1", dir=temp)
    with os.fdopen(descritor, "w", encoding="utf-8-sig", newline="\r\n") as arquivo:
        arquivo.write(SCRIPT_DESINSTALAR)
    script = Path(nome)
    comando = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
               "-File", str(script)]
    ambiente = {
        **os.environ,
        "CALLGAMING_PIDS": ",".join(str(p) for p in processos),
        "CALLGAMING_EXE": str(exe),
        "CALLGAMING_DADOS": str(dados) if dados else "",
        "CALLGAMING_RELATORIO": str(temp / RELATORIO_DESINSTALAR),
    }
    return comando, ambiente, script


# Windows: processo que continua depois que o app fecha, sem janela.
# NÃO usar DETACHED_PROCESS: ele cria o processo sem console nenhum, e o
# powershell.exe então fecha na hora com código 0 sem fazer nada.
# CREATE_NO_WINDOW dá a ele um console próprio, só que invisível.
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def _ler_saida(arquivo: Path) -> str:
    """No Windows a saída pode vir na codificação do sistema, não em UTF-8."""
    bruto = arquivo.read_bytes()
    try:
        return bruto.decode("utf-8").strip()
    except UnicodeDecodeError:
        return bruto.decode(locale.getpreferredencoding(False), errors="replace").strip()


def lancar_script(comando: list[str], ambiente: dict[str, str], saida: Path,
                  espera: float = 2.0) -> subprocess.Popen:
    """Lança o script solto do app, guardando o que ele escrever em ``saida``.

    Espera ``espera`` segundos: o script começa esperando o app fechar, então se
    ele já terminou nesse tempo é porque deu erro, e isso vai pro log do app.
    """
    base = CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    with open(saida, "wb") as arquivo:
        opcoes = dict(env=ambiente, stdin=subprocess.DEVNULL, stdout=arquivo,
                      stderr=subprocess.STDOUT, close_fds=True)
        try:
            # sai de um "job" do Windows, se houver, pra não morrer junto com o app
            processo = subprocess.Popen(comando, creationflags=base | CREATE_BREAKAWAY_FROM_JOB,  # nosec B603 B607
                                        **opcoes)
        except (OSError, ValueError):
            processo = subprocess.Popen(comando, creationflags=base, **opcoes)  # nosec B603 B607
    time.sleep(espera)
    codigo = processo.poll()
    if codigo is None:
        log.info("script de desinstalação rodando (pid %s)", processo.pid)
    else:
        texto = _ler_saida(saida)
        log.error("script de desinstalação terminou na hora (código %s): %s",
                  codigo, texto[:3000] or "sem saída")
    return processo


def agendar_desinstalacao(apagar_dados_tambem: bool) -> None:
    """Agenda a remoção do .exe (e dos dados) pra logo depois que o app fechar."""
    exe = caminho_executavel()
    if exe is None:
        raise RuntimeError("só no executável")
    dados = pasta_dados() if apagar_dados_tambem else None
    comando, ambiente, script = comando_desinstalar(exe, dados, processos_do_app())
    log.info("desinstalação agendada: exe=%s dados=%s script=%s", exe, dados or "-", script)
    lancar_script(comando, ambiente, script.with_suffix(".saida.txt"))
    if dados:
        fechar_log(dados)
