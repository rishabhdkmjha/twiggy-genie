# Twiggy Genie · Windows setup

[Twiggy Genie](../README.md) · [Quick start](../QUICK_START.md) · [Architecture](../ARCHITECTURE.md) · [Testing](../docs/TESTING_GUIDE.md) · [Live demo](https://twiggy-genie-api-p2kt.onrender.com/)

**Goal** · Run the website at [localhost:3000](http://localhost:3000/) and the API at [localhost:8000/docs](http://localhost:8000/docs). This path uses PowerShell, a project-local virtual environment, SQLite and the built-in planner. You can leave Docker and cloud credentials out of the setup.

## 1. Check your tools

Install Git, Python 3.12 and Node.js 22 with npm. In a fresh PowerShell terminal, check the executables.

```powershell
git --version
py -3.12 --version
node --version
npm.cmd --version
```

For a fresh checkout, run the commands below. If you already have the project open, use the folder containing `backend`, `frontend` and `scripts`.

```powershell
git clone https://github.com/rishabhdkmjha/twiggy-genie.git
Set-Location twiggy-genie
```

## 2. Install dependencies once

Run from the project root. Calling the virtual environment's Python directly avoids activation and execution-policy changes.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm.cmd ci --prefix frontend
```

## 3. Start the API in terminal one

Use these commands each time you start a fresh PowerShell session. The variables apply only to this terminal. They override provider and database settings from `backend/.env` without editing the file.

```powershell
$env:PYTHONUTF8 = "1"
$env:LLM_PROVIDER = "rule-based"
$env:DATABASE_URL = "sqlite:///./twiggy.db"
$env:PORT = "8000"
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe scripts\ensure_dataset.py
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Wait for the server to start. The first import downloads the organizer dataset and loads 120 restaurants and 3,000 dishes. Later runs reuse the local database.

**Checkpoint** · [Health](http://localhost:8000/health) should return `ok`. [Readiness](http://localhost:8000/ready) should return `ready`. Leave this terminal open.

<details>
<summary><strong>If the automatic download fails</strong></summary>

From the repository root, pass the official ZIP to the download script. Substitute your actual path.

```powershell
.\.venv\Scripts\python.exe scripts\download_dataset.py "C:\Downloads\twiggy_genie_v1.zip"
```

Repeat the import and server commands in the backend terminal. The script expects `restaurants.json`, `dishes.json`, `intents.json` and the dataset README. Keep the extracted files outside version control.

</details>

## 4. Start the website in terminal two

Open a new terminal at the repository root.

```powershell
Set-Location frontend
npm.cmd run dev
```

Open **[http://localhost:3000](http://localhost:3000)**. Sign up with fictional details. In Genie, ask `Show me paneer` and check that you can see results without changing the cart.

## 5. Stop and restart

Press **Ctrl+C** in each server terminal. To restart, repeat steps 3 and 4 from the repository root. Reinstall dependencies after changes to `requirements.txt` or `package-lock.json`.

The optional [Windows helper](../scripts/windows/start-backend.ps1) expects a root `.venv` and an existing `backend/.env`. Check the provider setting before using it. The direct commands above work without creating that file.

## Troubleshooting

| What you see | What to check |
| --- | --- |
| `py` or `npm.cmd` is missing | Reopen PowerShell after installing Python or Node. Verify the versions in step 1. |
| PowerShell blocks `npm.ps1` | Use `npm.cmd` as shown above. |
| `No module named app` | Run Uvicorn from `backend` with the root virtual environment's Python. |
| Port already in use | Check whether your previous server is still running. Stop your own previous instance before restarting. |
| `Not Found` on port 8000 | Open `/docs` for the API or port 3000 for the website. |
| Website opens but requests fail | Check `/ready`, the frontend API URL and `CORS_ORIGINS`. The default web origin is `http://localhost:3000`. |
| Chat asks for a Gemini key | Set `LLM_PROVIDER` to `rule-based` in the terminal that launches Uvicorn and restart it. |
| Local changes seem to disappear | Verify that you start from `backend`. The relative SQLite path resolves from the working directory. |

[Run tests](TESTING_GUIDE.md) · [Walk through the demo](DEMO.md) · [Deploy a copy](DEPLOYMENT.md)
