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

## Develop

You need Python 3.10+ and Node 22+.

```bash
# backend
cd backend
python -m venv .venv
source .venv/Scripts/activate   # Linux/Mac: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m playwright install chromium
CALLGAMING_DEV=1 python -m callgaming --sem-navegador   # PowerShell: $env:CALLGAMING_DEV=1

# frontend (another terminal)
cd ../frontend
npm install
npm run dev                      # opens at http://localhost:5173
```

To run it like the final app: `npm run build` in the frontend, then `python -m callgaming` in the backend (it serves `frontend/dist`).

### Tests

```bash
cd backend && ruff check . && pytest                 # everything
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
