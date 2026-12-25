> Historical document from the original ZIP. For this release use [deployment](DEPLOYMENT.md) and [audit](FINAL_AUDIT.md). Previous counts and setup assumptions may be obsolete.

# Windows setup guide (Windows 10/11, PowerShell, VS Code)

Commands were checked against this repository's files. They were **run in a Linux workspace** with the Linux equivalents; the PowerShell script and commands have **not been executed on a real Windows machine** by the author. If something differs on Windows, see section 19.

"Project root" = the folder that contains `backend`, `frontend`, `scripts`, `docs`, `QUICK_START.md`.

## 1. Software to install
| Software | Version | Notes |
|---|---|---|
| Python | 3.12 recommended (Render uses 3.12.8; tests also ran on 3.13) | python.org/downloads. Tick **Add python.exe to PATH**. Check: `py --version` |
| Node.js | LTS 20 or 22 (22 used for the recorded build) | nodejs.org. Check: `node --version`, `npm --version` |
| VS Code | current | code.visualstudio.com |
| Git | current | Only needed to push to GitHub (deployment). git-scm.com |

## 2. VS Code extensions (optional but useful)
Open VS Code, press **Ctrl+Shift+X**, search and install: **Python** (Microsoft), **Pylance**, and optionally **ESLint**/**Tailwind CSS IntelliSense**. Nothing needs them to run.

## 3. Extract the ZIP
Right-click `Twiggy_Genie_Complete_Project.zip`, **Extract All**, choose a short path such as `C:\Projects\`. Avoid OneDrive-synced folders (file locking slows `npm install`).
Checksum (optional): `Get-FileHash .\Twiggy_Genie_Complete_Project.zip -Algorithm SHA256` and compare with the value given with the download.

## 4. Open in VS Code
**File, Open Folder**, choose the extracted folder (the one containing `backend` and `frontend`). Open **Terminal, New Terminal**; it opens in the project root.

## 5. Check tools
Run from the project root:
```powershell
py --version
node --version
```

## 6. Dataset
The dataset is not stored in git. Step 11 downloads it (or you can use the optional dataset archive delivered separately: extract it into the project root so that `dataset\restaurants.json` exists).

## 7. Create the Python virtual environment
Run from the project root:
```powershell
py -3.12 -m venv .venv
```
(If you only have 3.13: `py -3.13 -m venv .venv`.)

## 8. Activate it (PowerShell)
Run from the project root:
```powershell
.\.venv\Scripts\Activate.ps1
```
The prompt gains `(.venv)`. If you see "running scripts is disabled": `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, answer `Y`, retry. In VS Code, **Ctrl+Shift+P, Python: Select Interpreter**, choose `.venv`.

## 9. Install Python dependencies
From the project root, venv active:
```powershell
pip install -r backend\requirements.txt
```

## 10. Configure `.env`
The backend reads `backend\.env` (it loads `.env` from the folder it is started in, which is `backend`). From the project root:
```powershell
Copy-Item backend\.env.local.example backend\.env
```
Contents (safe for local use): SQLite database file `backend\twiggy.db`, `LLM_PROVIDER=rule-based` (deterministic planner, **not an LLM**), `CORS_ORIGINS=http://localhost:3000`, `DATASET_DIR=../dataset`, empty `GEMINI_API_KEY`.
Do **not** copy the root `.env.example` as-is: its `DATABASE_URL` is a PostgreSQL placeholder and would fail locally. `.env` is git-ignored; never commit it.
Edit files in VS Code (UTF-8). Avoid creating `.env` with `>` redirection in Windows PowerShell 5 (it writes UTF-16).
For real Gemini later: set `LLM_PROVIDER=gemini` and type your key after `GEMINI_API_KEY=` in the file yourself.

## 11. Download and import the dataset
Download (project root, venv active):
```powershell
python scripts\download_dataset.py
```
Expected last line: `dataset ready in ...\dataset`. It downloads the organiser's zip from the CloudFront URL in the script. If it is unreachable, extract `twiggy_genie_v1.zip` yourself so that `dataset\restaurants.json`, `dishes.json`, `intents.json` exist, or run `python scripts\download_dataset.py C:\path\to\twiggy_genie_v1.zip`.
Import happens in step 12/14 (after the database tables exist).

## 12. Initialise the database and run Alembic migrations
Run from `backend` (the Alembic config `backend\alembic.ini` is there):
```powershell
cd backend
alembic upgrade head
```
With SQLite this creates `backend\twiggy.db` with all tables (migrations `0001_initial_schema`, `0002_conversations`).
Then import the dataset (still in `backend`):
```powershell
python scripts\import_dataset.py
```
This reads `..\dataset` (per `DATASET_DIR`). The importer is an idempotent upsert, so re-running it is safe. `python scripts\ensure_dataset.py` only imports when the DB has fewer than 120 restaurants / 3000 dishes. Expected data: **120 restaurants, 3000 dishes**.

## 13. Bash scripts vs PowerShell
`backend\scripts\start.sh` needs bash (it is used on Render). On Windows use the helper `scripts\windows\start-backend.ps1`, which does the same three things (migrate, import if empty, start server).

## 14. Start the FastAPI backend
Easiest, from the project root (venv does not need to be active; the script uses `.venv`):
```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\start-backend.ps1
```
Manual equivalent, from `backend`, venv active:
```powershell
cd backend
alembic upgrade head
python scripts\ensure_dataset.py
$env:PORT = "8000"
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
`$env:PORT` matters: the Genie agent calls its own `/mcp` at `http://127.0.0.1:$PORT/mcp`. If you use another port, set `PORT` to it (or set `MCP_INTERNAL_URL`).
Check: http://localhost:8000/health returns `{"status":"ok"}`; http://localhost:8000/docs shows the API.

## 15. The MCP server
It does **not** run separately. It is mounted inside the same FastAPI process at `http://localhost:8000/mcp` (Streamable HTTP, Bearer token required). Nothing extra to start. Testing: `docs/TESTING_GUIDE.md` section D.

## 16. Start the Next.js frontend
Open a second terminal. From the project root:
```powershell
cd frontend
npm install
npm run dev
```
`npm install` is needed once (and after `package.json` changes). The API URL defaults to `http://localhost:8000`; to change it create `frontend\.env.local` containing `NEXT_PUBLIC_API_URL=http://localhost:8000` and restart `npm run dev`.

## 17. Open the app
**http://localhost:3000**. Use `localhost` exactly: backend CORS allows `http://localhost:3000`, not `127.0.0.1`. Sign up (pick diet/allergens), open **Chat**, try "order something spicy under 300, no peanuts, I am vegetarian".
Note: with `LLM_PROVIDER=rule-based` the replies come from the deterministic planner, not an AI model.

## 18. Stop and restart
- Stop: click the terminal, press **Ctrl+C** (once; wait a few seconds). Close extra terminals.
- Restart backend: repeat step 14. Restart frontend: `cd frontend; npm run dev`.
- Reset the local data: stop the backend, delete `backend\twiggy.db`, start the backend again (migrations and import re-run).
- Port already in use: `Get-NetTCPConnection -LocalPort 8000 | Select OwningProcess`, then `Stop-Process -Id <id>`.

## 19. Alternative: Docker
`docker-compose.yml` starts Postgres + API + web (`docker compose up --build`, from the project root, needs Docker Desktop). It was not run in the build workspace.

## 20. Windows-specific troubleshooting
| Problem | Fix |
|---|---|
| `py` not found | Reinstall Python with the launcher, or use `python` |
| `Activate.ps1 cannot be loaded` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `pip install` fails on a package | Upgrade pip: `python -m pip install --upgrade pip`; use Python 3.12 |
| `alembic` not recognised | venv not active; use `python -m alembic upgrade head` |
| `invalid ... DATABASE_URL` / connection refused | `backend\.env` still has the placeholder Postgres URL; use `sqlite:///./twiggy.db` |
| Browser shows network/CORS error | Open `http://localhost:3000` (not 127.0.0.1); backend must be running |
| Chat says it cannot reach tools | `PORT` mismatch; see step 14 |
| `npm install` very slow/locked | Move the project out of OneDrive |
