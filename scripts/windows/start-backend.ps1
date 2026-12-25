# Windows helper: migrate DB, import dataset if empty, start the API + MCP server on http://127.0.0.1:8000
# Equivalent of backend/scripts/start.sh (which needs bash). Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File scripts\windows\start-backend.ps1
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Virtual environment not found at $py. Create it first (docs/WINDOWS_SETUP_GUIDE.md, step 7)." }
if (-not (Test-Path (Join-Path $root "backend\.env"))) { throw "backend\.env not found. Run: Copy-Item backend\.env.local.example backend\.env" }
Set-Location (Join-Path $root "backend")
$env:PORT = "8000"   # the Genie agent calls its own /mcp on this port
& $py -m alembic upgrade head;               if ($LASTEXITCODE -ne 0) { throw "alembic failed" }
& $py scripts\ensure_dataset.py;             if ($LASTEXITCODE -ne 0) { throw "dataset import failed" }
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
