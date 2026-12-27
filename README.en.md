# callGaming

[Português](README.md) · **English**

Call your squad to play with one click: it messages your friends on **Discord**, **WhatsApp**, **Instagram** and **email**, then launches your game.

Everything runs on your PC: a Python backend (FastAPI) sends the messages and a web panel (React) lets you set things up at `http://127.0.0.1:8765`. The panel is available in English and Portuguese.

| Platform | How it sends | Risk |
|---|---|---|
| Discord | DM from your own bot (official Discord API) | none: it's the official way |
| Email | SMTP from your account (app password on Gmail) | none |
| WhatsApp | WhatsApp Web in a silent browser, using your session | low, unofficial |
| Instagram | Direct in a silent browser, using your session | medium: Instagram sometimes asks for verification |

## Use it

1. On GitHub: **Actions → Gerar app (manual) → Run workflow** (choose Windows).
2. Download `callGaming-Windows` from *Artifacts*, extract it and open `callGaming.exe`.
3. The panel opens in your browser. Set up the game, contacts and accounts in **Settings**.
4. For WhatsApp/Instagram, click **Log in** once (the first time it downloads Chromium, which takes a bit).

To quit, use **Close app** in the panel.

### What you can set up

- **Game:** the app finds the games installed through **Steam**, **Epic Games**, **Riot** (VALORANT, LoL…), **GOG**, **Ubisoft Connect**, **Battle.net** and **EA app** every time it opens; just pick one from the list. You can still enter a path and arguments by hand. Your last 10 games stay saved and you can switch between them on the home screen.
- **Missing games:** if a game in the list was uninstalled or moved, it shows up marked and you can remove it (one by one or all at once).
- **Game already open:** if the game is already running, the app doesn't open it again; it just calls the squad.
- **Automatic check:** when it opens (and when you change something), it checks that everything is ready to play: the game, the bot token, the email login, the WhatsApp/Instagram login and whether each channel has contacts. **Only channels that are on** are checked.
- **Start with Windows** (option in **Settings → App**, `.exe` only): opens hidden when the PC starts. Turning the option off removes it from Windows startup. There's also a button to create a desktop shortcut.
- **New version:** when it opens, it checks the latest GitHub Release and shows a notice with the link. It only tells you: it never downloads anything on its own. You can turn it off in **Settings → App**.
- **Messages:** one per line, a random one for each person. They support `{nome}` (contact name), `{jogo}` (game) and `{hora}` (time), with a preview.
- **Delay between messages:** a pause between people (0 to 30 s).
- **Send silently** (on by default, in **Settings → WhatsApp & Instagram**): the browser works without showing up, without sound and without pulling you out of the game. On Windows it's the same Chromium used to log in, opened off-screen; if that fails, it uses headless mode. Turn it off to watch it send. Logging in always opens a window.
- **Connection tests:** check your Discord token (shows the bot name) and your email login without sending anything.
- **Language:** English or Portuguese (selector at the top). The first time, it follows your browser language.
- The home screen shows what each platform still needs and takes you straight to where you fix it.

### Where your data lives

Everything stays **only on your computer**, in `%LOCALAPPDATA%\callGaming` (on Windows, usually `C:\Users\<you>\AppData\Local\callGaming`; on Linux/Mac, `~/.callgaming`). It is **not** next to the `.exe`. To open it, paste `%LOCALAPPDATA%\callGaming` into File Explorer's address bar. The path is also shown in the panel under **Settings → Your data**.

| What | File/folder | Contains |
|---|---|---|
| Settings | `config.json` | game, recent games, games found on the PC, contacts, messages, language |
| Passwords and tokens | `.env` | bot token and email password (**never** sent back to the browser, never goes to git) |
| Browser session | `perfil_navegador/` | WhatsApp/Instagram login, cookies, history and cache |
| Error logs | `callgaming.log` | errors, to help track down problems |
| Downloaded browser (`.exe` only) | `navegador-chromium/` | the Chromium used for WhatsApp/Instagram |

Also:

- `%TEMP%\_MEI…`: the `.exe` unpacks itself there every time it opens and the app deletes it when it closes. Nothing of yours is kept there.
- When running from source, Chromium lives in `%LOCALAPPDATA%\ms-playwright`, Playwright's default folder, which other programs may also use.
- To use a different data folder (for testing, for example), set the `CALLGAMING_DATA` variable before opening the app.
- With **Start with Windows** on, the app creates the `callGaming` value in `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run` (your user only). Turning the option off or uninstalling the app removes it.

### Delete your data

In **Settings → Your data → Delete all data**, type `DELETE` to confirm. It deletes contacts, messages, passwords, the WhatsApp/Instagram session (cookies, history and cache) and the logs. The app stays installed and starts over. Only the downloaded Chromium is kept, since it's a program, not your data.

You can do the same by hand: close the app and delete the `%LOCALAPPDATA%\callGaming` folder.

### Uninstall

In the `.exe`, go to **Settings → Uninstall** and choose:

- **Just the app:** deletes `callGaming.exe` and keeps your settings, so you can use them again if you reinstall. Either way, the app is also removed from Windows startup.
- **App and all data:** deletes the `.exe` and the whole `%LOCALAPPDATA%\callGaming` folder, including passwords, browser session, logs and the downloaded Chromium. Nothing is left behind.

After you type `UNINSTALL` to confirm, the app closes and finishes the removal by itself in the background. Windows doesn't allow deleting a program while it's open, so the removal happens right after it closes.

By hand: close the app, delete `callGaming.exe` and, to remove everything, the `%LOCALAPPDATA%\callGaming` folder. If you used an older `.exe` (from before Chromium moved into the data folder), the downloaded browser may be in `%LOCALAPPDATA%\ms-playwright`. Delete that folder too, if none of your other programs use Playwright.

When running from source: use **Delete all data**, then delete the project folder (including `.venv` and `node_modules`).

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
| `gerar-app.yml` | manual | runs CI, packages with PyInstaller, tests the executable and publishes it in Artifacts; with **Publicar como Release** it creates the `v<version>` Release (the one the app checks to tell you about new versions) |

\* CodeQL and dependency review only run on public repositories (private ones need GitHub Advanced Security).

## Local API security

- listens only on `127.0.0.1`;
- rejects a `Host` other than its own address (DNS rebinding) and an `Origin` from another site (CSRF);
- every route requires an `X-Token` generated on each run, and no CORS is allowed;
- validates all input (Instagram links only from `instagram.com/direct`, no line breaks in email headers or in `.env`, game only `.exe`/shortcut/`steam://`/Epic/`uplay://`/`battlenet://`; game detection only **reads** the launchers' manifests, treats their content as untrusted and nothing leaves the PC);
- secrets live in the data folder's `.env` and the API only tells whether they exist (validation errors don't echo the input either);
- no public `/docs`, with CSP, `X-Frame-Options` and `nosniff` headers.

## Structure

```
backend/
  callgaming/   api.py (routes and protections) · app.py (startup) · config.py (config.json + .env)
                envios.py (Discord, email) · navegador.py (WhatsApp, Instagram) · silencioso.py (off-screen browser) · jogo.py · detectar.py (game detection) · verificacao.py (what's missing to play)
                sistema.py (game already open, start with Windows, shortcut) · atualizacao.py (Releases)
                i18n.py · dados.py (delete/uninstall)
  tests/
frontend/
  src/          App.tsx · api.ts · i18n.tsx (pt/en texts) · validar.ts · componentes/
.github/workflows/
```
