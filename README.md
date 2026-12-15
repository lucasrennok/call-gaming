# callGaming

**Português** · [English](README.en.md)

Chama a galera pra jogar com um clique: manda mensagem no **Discord**, **WhatsApp**, **Instagram** e **email** e abre o jogo.

Tudo roda no seu PC: um backend em Python (FastAPI) faz os envios e um painel web (React) serve pra configurar, em `http://127.0.0.1:8765`.

| Plataforma | Como envia | Risco |
|---|---|---|
| Discord | DM por um bot oficial (API do Discord) | nenhum: é o jeito oficial |
| Email | SMTP da sua conta (senha de app no Gmail) | nenhum |
| WhatsApp | WhatsApp Web num navegador invisível, com a sua sessão | baixo, não oficial |
| Instagram | Direct num navegador invisível, com a sua sessão | médio: o Instagram às vezes pede verificação |

## Usar

1. No GitHub: **Actions → Gerar app (manual) → Run workflow** (escolha Windows).
2. Baixe o `callGaming-Windows` em *Artifacts*, extraia e abra o `callGaming.exe`.
3. O painel abre no navegador. Configure o jogo, os contatos e as contas em **Configurações**.
4. Pra WhatsApp/Instagram, clique em **Fazer login** uma vez (na primeira vez ele baixa o Chromium, demora um pouco).

Pra fechar, use **Fechar app** no painel.

### O que dá pra configurar

- **Jogo:** caminho, argumentos e um nome. Os últimos 10 jogos usados ficam salvos e dá pra trocar direto na tela inicial.
- **Mensagens:** uma por linha, sorteadas pra cada pessoa. Aceitam `{nome}` (nome do contato), `{jogo}` e `{hora}`, com prévia.
- **Intervalo entre mensagens:** pausa entre uma pessoa e outra (0 a 30 s).
- **Testes de conexão:** botão pra conferir o token do Discord (mostra o nome do bot) e o login do email, sem mandar nada.
- A tela inicial mostra o que falta pra cada plataforma funcionar e leva direto pra onde resolver.
- **Idioma:** o painel funciona em português e inglês (seletor no topo). Na primeira vez ele usa o idioma do navegador.

### Onde ficam os dados

Em `%LOCALAPPDATA%\callGaming` (Windows) ou `~/.callgaming`:

- `config.json`: jogo, contatos, mensagens;
- `.env`: token do bot e senha do email (**nunca** volta pro navegador, nunca vai pro git);
- `perfil_navegador/`: sessão do WhatsApp/Instagram;
- `callgaming.log`: erros.

## Rodar pelo código-fonte

Precisa de **Python 3.10 ou mais novo** e **Node 22 ou mais novo**.

> No Windows, instale o Python do [python.org](https://www.python.org/downloads/) (ou `winget install Python.Python.3.13`). O Python do MSYS2/UCRT64 costuma falhar ao instalar as dependências. Pra ver quais versões você tem: `py -0`.

### 1. Frontend (uma vez, e de novo só quando mudar o código dele)

```bash
cd frontend
npm install
npm run build        # gera frontend/dist e termina; não fica rodando
```

### 2. Backend (só na primeira vez)

```bash
cd ../backend
py -3.13 -m venv .venv          # troque 3.13 pela sua versão (3.10+); Linux/Mac: python3 -m venv .venv
```

Ative o ambiente (escolha o seu terminal):

| Terminal | Comando |
|---|---|
| Git Bash / MSYS2 (UCRT64) | `source .venv/Scripts/activate` |
| PowerShell | `.venv\Scripts\Activate.ps1` |
| cmd | `.venv\Scripts\activate.bat` |
| Linux / Mac | `source .venv/bin/activate` |

Aparece `(.venv)` no começo da linha. Depois:

```bash
pip install -r requirements.txt
python -m playwright install chromium   # navegador do WhatsApp/Instagram
```

### 3. Rodar

```bash
python -m callgaming
```

O painel abre sozinho em `http://127.0.0.1:8765`. Deixe esse terminal aberto: é ele que serve a página. Pra parar, use **Fechar app** no painel ou Ctrl+C.

Das próximas vezes, é só entrar em `backend`, ativar o ambiente e rodar `python -m callgaming`.

### Senhas e tokens

Não precisa criar `.env` nenhum. O token do bot e a senha do email são preenchidos pelo painel, em **Configurações**, e ficam em `%LOCALAPPDATA%\callGaming\.env`. O `.env.example` da raiz é só documentação das chaves.

### Problemas comuns

- **`No suitable Python runtime found`:** essa versão do Python não está instalada. Veja as que existem com `py -0` ou instale uma 3.10+.
- **Página em branco / "Carregando…" pra sempre:** o backend não está rodando. Confira o terminal do passo 3.
- **`ModuleNotFoundError: No module named 'uvicorn'`:** o ambiente não está ativo (falta o `(.venv)`) ou faltou o `pip install`.
- **Avisos de `contentscript.js` no console:** vêm de extensões do navegador, não do app.

## Desenvolver

Pra mexer no frontend com recarga automática, rode os dois ao mesmo tempo:

```bash
# terminal 1: backend aceitando o Vite
cd backend
source .venv/Scripts/activate
pip install -r requirements-dev.txt
CALLGAMING_DEV=1 python -m callgaming --sem-navegador   # PowerShell: $env:CALLGAMING_DEV=1; cmd: set CALLGAMING_DEV=1

# terminal 2: frontend
cd frontend
npm run dev          # abre em http://localhost:5173
```

Pra testar sem mexer nos seus dados de verdade: `CALLGAMING_DATA=/tmp/callgaming-teste python -m callgaming`.

### Testes

```bash
cd backend && pip install -r requirements-dev.txt && ruff check . && pytest   # tudo
cd backend && pytest -m seguranca -v                 # só as proteções
cd frontend && npm run typecheck && npm test
```

## Workflows

| Workflow | Quando roda | O que faz |
|---|---|---|
| `ci.yml` | push na main e PR | ruff + pytest (Windows e Linux, Python 3.11 e 3.13), typecheck + vitest + build, e um teste de integração com o app rodando |
| `seguranca.yml` | push, PR, toda segunda e manual | testes de segurança, Bandit, pip-audit, npm audit, Gitleaks, CodeQL* e revisão de dependências* |
| `gerar-app.yml` | manual | roda o CI, empacota com PyInstaller, testa o executável e publica em Artifacts |

\* CodeQL e dependency review só rodam em repositório público (em privado precisam do GitHub Advanced Security).

## Segurança da API local

- escuta só em `127.0.0.1`;
- recusa `Host` diferente do próprio endereço (DNS rebinding) e `Origin` de outro site (CSRF);
- toda rota exige um `X-Token` gerado a cada execução e não há CORS liberado;
- valida tudo que entra (links do Instagram só de `instagram.com/direct`, nada de quebra de linha em cabeçalho de email ou no `.env`, jogo só `.exe`/atalho/`steam://`/Epic);
- segredos ficam no `.env` da pasta de dados e a API só informa se existem;
- sem `/docs` público, com cabeçalhos CSP, `X-Frame-Options` e `nosniff`.

## Estrutura

```
backend/
  callgaming/   api.py (rotas e proteções) · app.py (inicia) · config.py (config.json + .env)
                envios.py (Discord, email) · navegador.py (WhatsApp, Instagram) · jogo.py · i18n.py
  tests/
frontend/
  src/          App.tsx · api.ts · i18n.tsx (textos pt/en) · validar.ts · componentes/
.github/workflows/
```
