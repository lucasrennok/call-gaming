# callGaming

[Português](README.md) · **English**

Call your squad to play with one click: it messages your friends on **Discord**, **WhatsApp**, **Instagram** and **email**, then launches your game.

Everything runs on your PC: a Python backend (FastAPI) sends the messages and a web panel (React) lets you set things up at `http://127.0.0.1:8765`. The panel is available in English and Portuguese.

| Platform | How it sends | Risk |
|---|---|---|
| Discord | DM from your own bot (official Discord API) | none: it's the official way |
| Email | SMTP from your account (app password on Gmail) | none |
| WhatsApp | WhatsApp Web in a hidden browser, using your session | low, unofficial |
| Instagram | Direct in a hidden browser, using your session | medium: Instagram sometimes asks for verification |

## Use it

1. On GitHub: **Actions → Gerar app (manual) → Run workflow** (choose Windows).
2. Download `callGaming-Windows` from *Artifacts*, extract it and open `callGaming.exe`.
3. The panel opens in your browser. Set up the game, contacts and accounts in **Settings**.
4. For WhatsApp/Instagram, click **Log in** once (the first time it downloads Chromium, which takes a bit).

To quit, use **Close app** in the panel.

### What you can set up

- **Game:** path, arguments and a name. Your last 10 games stay saved and you can switch between them on the home screen.
- **Messages:** one per line, a random one for each person. They support `{nome}` (contact name), `{jogo}` (game) and `{hora}` (time), with a preview.
- **Delay between messages:** a pause between people (0 to 30 s).
- **Connection tests:** check your Discord token (shows the bot name) and your email login without sending anything.
- **Language:** English or Portuguese (selector at the top). The first time, it follows your browser language.
- The home screen shows what each platform still needs and takes you straight to where you fix it.

### Where your data lives

In `%LOCALAPPDATA%\callGaming` (Windows) or `~/.callgaming`:

- `config.json`: game, contacts, messages, language;
- `.env`: bot token and email password (**never** sent back to the browser, never goes to git);
- `perfil_navegador/`: WhatsApp/Instagram session;
- `callgaming.log`: errors.

## Run from source

You need **Python 3.10 or newer** and **Node 22 or newer**.

> On Windows, install Python from [python.org](https://www.python.org/downloads/) (or `winget install Python.Python.3.13`). The MSYS2/UCRT64 Python often fails to install the dependencies. To see which versions you have: `py -0`.

### 1. Frontend (once, and again only when its code changes)

```bash
cd frontend
npm install
npm run build        # creates frontend/dist and exits; it doesn't keep running
```

### 2. Backend (first time only)

```bash
cd ../backend
py -3.13 -m venv .venv          # use your version (3.10+); Linux/Mac: python3 -m venv .venv
```

Activate the environment (pick your terminal):

| Terminal | Command |
|---|---|
| Git Bash / MSYS2 (UCRT64) | `source .venv/Scripts/activate` |
| PowerShell | `.venv\Scripts\Activate.ps1` |
| cmd | `.venv\Scripts\activate.bat` |
| Linux / Mac | `source .venv/bin/activate` |

You'll see `(.venv)` at the start of the line. Then:

```bash
pip install -r requirements.txt
python -m playwright install chromium   # browser for WhatsApp/Instagram
```

### 3. Run

```bash
python -m callgaming
```

The panel opens at `http://127.0.0.1:8765`. Keep that terminal open: it serves the page. To stop, use **Close app** in the panel or Ctrl+C.

Next time, just go to `backend`, activate the environment and run `python -m callgaming`.

### Passwords and tokens

You don't need to create any `.env`. The bot token and the email password are filled in the panel, under **Settings**, and are stored in `%LOCALAPPDATA%\callGaming\.env`. The `.env.example` at the root only documents the keys.

### Common problems

- **`No suitable Python runtime found`:** that Python version isn't installed. List what you have with `py -0` or install 3.10+.
- **Blank page / "Loading…" forever:** the backend isn't running. Check the terminal from step 3.
- **`ModuleNotFoundError: No module named 'uvicorn'`:** the environment isn't active (no `(.venv)`) or `pip install` was skipped.
- **`contentscript.js` warnings in the console:** they come from browser extensions, not from the app.

## Develop

To work on the frontend with live reload, run both at the same time:

```bash
# terminal 1: backend accepting Vite
cd backend
source .venv/Scripts/activate
pip install -r requirements-dev.txt
CALLGAMING_DEV=1 python -m callgaming --sem-navegador   # PowerShell: $env:CALLGAMING_DEV=1; cmd: set CALLGAMING_DEV=1

# terminal 2: frontend
cd frontend
npm run dev          # opens at http://localhost:5173
```

To test without touching your real data: `CALLGAMING_DATA=/tmp/callgaming-teste python -m callgaming`.

### Tests

```bash
cd backend && pip install -r requirements-dev.txt && ruff check . && pytest   # everything
cd backend && pytest -m seguranca -v                 # security checks only
cd frontend && npm run typecheck && npm test
```

## Workflows

| Workflow | When | What it does |
|---|---|---|
| `ci.yml` | push to main and PRs | ruff + pytest (Windows and Linux, Python 3.11 and 3.13), typecheck + vitest + build, and an integration test with the app running |
| `seguranca.yml` | push, PRs, every Monday and manual | security tests, Bandit, pip-audit, npm audit, Gitleaks, CodeQL* and dependency review* |
| `gerar-app.yml` | manual | runs CI, packages with PyInstaller, tests the executable and publishes it in Artifacts |

\* CodeQL and dependency review only run on public repositories (private ones need GitHub Advanced Security).

## Local API security

- listens only on `127.0.0.1`;
- rejects a `Host` other than its own address (DNS rebinding) and an `Origin` from another site (CSRF);
- every route requires an `X-Token` generated on each run, and no CORS is allowed;
- validates all input (Instagram links only from `instagram.com/direct`, no line breaks in email headers or in `.env`, game only `.exe`/shortcut/`steam://`/Epic);
- secrets live in the data folder's `.env` and the API only tells whether they exist (validation errors don't echo the input either);
- no public `/docs`, with CSP, `X-Frame-Options` and `nosniff` headers.

## Structure

```
backend/
  callgaming/   api.py (routes and protections) · app.py (startup) · config.py (config.json + .env)
                envios.py (Discord, email) · navegador.py (WhatsApp, Instagram) · jogo.py · i18n.py
  tests/
frontend/
  src/          App.tsx · api.ts · i18n.tsx (pt/en texts) · validar.ts · componentes/
.github/workflows/
```
