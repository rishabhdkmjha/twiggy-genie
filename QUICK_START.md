> Historical document from the original ZIP. For this release use [deployment](docs/DEPLOYMENT.md) and [audit](docs/FINAL_AUDIT.md). Previous counts and setup assumptions may be obsolete.

# Twiggy Genie: Quick Start (read this first)

**What it is.** Twiggy Genie is an AI food-ordering assistant. You chat ("veg biryani under 300, no peanuts"); it searches restaurants, builds a cart, shows an order preview, and only places the order after you confirm. It has three parts: a **FastAPI backend** (REST API), an **MCP server** (8 tools at `/mcp`, same process as the backend), and a **Next.js web app**.

**Nothing is deployed yet.** This ZIP runs locally. Deployment is your job: `docs/DEPLOYMENT.md`.

## 1. Software you need (Windows 10/11)
- Python **3.12** (3.13 also ran the tests in the build workspace), from python.org. Tick "Add python.exe to PATH".
- Node.js **LTS (20 or 22)**, from nodejs.org.
- VS Code (+ the *Python* extension). Git is optional locally, required for deployment.
- No database and no API key are needed locally.

## 2. Open the right folder
Extract the ZIP, then in VS Code: **File, Open Folder**, choose the folder that contains `QUICK_START.md`, `backend`, `frontend`. Open a terminal: **Terminal, New Terminal** (PowerShell). Every command below starts in that folder (the "project root").

## 3. One-time setup (project root)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
Copy-Item backend\.env.local.example backend\.env
python scripts\download_dataset.py
cd frontend
npm install
cd ..
```
If `Activate.ps1` is blocked: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then retry.
`backend\.env` is already set for local use (SQLite file, offline rule-based planner, no key). It is **not** the real Gemini AI; see `docs/TESTING_GUIDE.md` section E to add your key in the file yourself.

## 4. Start the backend (terminal 1, project root)
```powershell
powershell -ExecutionPolicy Bypass -File scripts\windows\start-backend.ps1
```
Wait for "Uvicorn running on http://127.0.0.1:8000". Check: http://localhost:8000/health shows `{"status":"ok"}`.

## 5. Start the frontend (terminal 2)
```powershell
cd frontend
npm run dev
```

## 6. Open the app
**http://localhost:3000** (use `localhost`, not `127.0.0.1`, or CORS blocks the calls). Sign up, then open Chat.
API docs: http://localhost:8000/docs. MCP endpoint: http://localhost:8000/mcp (needs a Bearer token).

## 7. Basic tests (terminal 3, backend folder, venv active)
```powershell
.\.venv\Scripts\Activate.ps1
cd backend
pytest
```
Recorded result in the build workspace: **77 passed, 1 skipped**. More tests: `docs/TESTING_GUIDE.md`.

## 8. Stop / restart
Press **Ctrl+C** in each terminal. Start again with steps 4 and 5.

## Where to go next
`docs/WINDOWS_SETUP_GUIDE.md` (detail) | `docs/TESTING_GUIDE.md` | `docs/DEPLOYMENT.md` | `PROJECT_HANDOVER.md` (status and limits).
