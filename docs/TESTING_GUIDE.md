> Historical document from the original ZIP. For this release use [deployment](DEPLOYMENT.md) and [audit](FINAL_AUDIT.md). Previous counts and setup assumptions may be obsolete.

# Testing guide

How to verify Twiggy Genie yourself. Every section has: command, expected output, what success means, common errors.

**Reading the outputs.** "Recorded" = what actually happened in the build workspace (Linux, Python 3.13, Node 22) on 2026-12-24. "Expected" = what you should see; on Windows, timings and paths will differ. Anything not run live is marked **NOT RUN**.

All commands assume Windows PowerShell, with the venv active (`.\.venv\Scripts\Activate.ps1` from the project root) unless stated.

## A. Backend tests
From `backend`:
```powershell
cd backend
pytest
```
Recorded: `77 passed, 1 skipped` (about 20 s). The 1 skip is the PostgreSQL race test, which needs `TEST_POSTGRES_URL` (section B). Tests use throw-away SQLite copies of the real dataset; no key or server is needed (`tests/test_mcp.py` starts its own local server).
Covers: auth, user isolation, diet, allergens, budget, prompt injection, closed restaurants, confirmation expiry/single use/cart-change invalidation, MCP tool auth, multi-turn agent, G2/G3, `/health`, Gemini request building (offline).
Common errors: `ModuleNotFoundError` (venv not active / requirements not installed: `pip install -r backend\requirements.txt`); `dataset ... not found` (run `python scripts\download_dataset.py` from the project root); run one file: `pytest tests\test_orders.py -q`; show details: `pytest -x -vv`.
Windows caveat: not run on real Windows by the author. Failures there are worth reporting with the full output.

## B. PostgreSQL concurrency test
Proves that 8 parallel `place_order` calls on one confirmation create exactly one order. Needs a real PostgreSQL that is **migrated and has the dataset imported**. Use a throw-away database: a local Postgres, a free Neon project/branch, or Docker.
Option 1, Docker (Docker Desktop; from the project root):
```powershell
docker run --name twiggy-pg -e POSTGRES_USER=twiggy -e POSTGRES_PASSWORD=twiggy -e POSTGRES_DB=twiggy -p 5432:5432 -d postgres:16
```
(`twiggy`/`twiggy` is a throw-away local password, same as `docker-compose.yml`.) Then, from `backend`:
```powershell
cd backend
$env:DATABASE_URL = "postgresql://twiggy:twiggy@localhost:5432/twiggy"
alembic upgrade head
python scripts\import_dataset.py
$env:TEST_POSTGRES_URL = $env:DATABASE_URL
pytest tests\test_postgres_concurrency.py -v
```
Recorded (Linux, local Postgres 16): `1 passed`. Expected: `1 passed`; without `TEST_POSTGRES_URL`: `1 skipped`.
Common errors: `connection refused` (container not running: `docker ps`); `relation "users" does not exist` (migrations not run); `StopIteration` (dataset not imported). Clear after: `Remove-Item Env:DATABASE_URL, Env:TEST_POSTGRES_URL` and `docker rm -f twiggy-pg`. Do not point this at your production Neon database; use a separate branch/database.

## C. Frontend checks
From `frontend` (first `npm install`):
```powershell
cd frontend
npm install
npx tsc --noEmit
npm run build
npm run dev
```
- Type check: recorded **no output, exit 0** (clean). Errors print `file(line,col): error TSxxxx`. (`npm run lint` runs the same `tsc --noEmit`.)
- Build: recorded success, 11 routes. Expected: `Compiled successfully` and a route table (login, signup, chat, restaurants, restaurants/[id], cart, orders, orders/[id], profile and others).
- Dev server: expected `Ready` and http://localhost:3000. It needs the backend (section A of QUICK_START) for data.
Common errors: `EPERM`/locked files (OneDrive; move folder); port 3000 busy (`npm run dev -- -p 3001`, then add that origin to `CORS_ORIGINS` in `backend\.env`); wrong Node (use 20 or 22).

## D. MCP testing (MCP Inspector)
1. Start the backend (port 8000 below; replace if different).
2. Create a test token. This needs no signup:
```powershell
Invoke-RestMethod -Method Post http://localhost:8000/api/eval/token -ContentType "application/json" -Body '{"profile":{"diet":"veg","allergens":[],"city":"Delhi"}}'
```
Expected: `{"token": "tg_..."}` only. (If your body format is rejected, check the schema at http://localhost:8000/docs under `POST /api/eval/token`.) Treat the token like a password; it is only for your local DB.
3. Inspector (needs Node):
```powershell
npx @modelcontextprotocol/inspector
```
It opens a browser UI. Choose transport **Streamable HTTP**, URL `http://localhost:8000/mcp`, add header `Authorization: Bearer <your token>`, **Connect**, then **Tools, List Tools**.
CLI alternative (recorded as used on Linux, listed the tools and called `add_to_cart`):
```powershell
npx @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http --header "Authorization: Bearer <token>" --method tools/list
```
Expected: exactly these 8 tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
Without the header the server must answer **401** (also covered by `tests\test_mcp.py`).
Common errors: "connection failed" (use Streamable HTTP, not SSE; URL must end `/mcp`); 401 (token missing/typo); 404 on `/mcp/` vs `/mcp` (use exactly `/mcp`).

## E. Gemini testing (live; needs your key)
Recorded: **NOT RUN** (the author had no key). Offline request-building tests pass in section A.
Put the key in `backend\.env` yourself (open it in VS Code): `LLM_PROVIDER=gemini` and `GEMINI_API_KEY=<your key>`; `GEMINI_MODEL` defaults to `gemini-3.8-flash` (fallback `gemini-3.5-flash-lite` if your account rejects it). Or for one session only: `$env:GEMINI_API_KEY = Read-Host "key"` (typed locally; not echoed to chat).
From `backend`:
```powershell
cd backend
python scripts\check_gemini.py
```
Expected on success: `[1] plain response (...): 'pong' ...` then `[2]` a real `search_restaurants` tool call, and exit code 0 (`$LASTEXITCODE`). Without a key it prints `SKIPPED: GEMINI_API_KEY is not set...` and exits 2. It only prints success it observed.
Optional end-to-end (a full Genie turn through a running backend's `/mcp`, local or deployed):
```powershell
python scripts\check_gemini.py --e2e http://localhost:8000
```
(For a deployed one use `https://YOUR-BACKEND.onrender.com`.)
Common errors: 400/404 model not found (change `GEMINI_MODEL`); 403/API key invalid; 429 quota (free-tier limits; wait or use `gemini-3.5-flash-lite`); the free tier may use your prompts to improve Google products, so do not send private data.

## F. Evaluation (40 sample intents)
From the project root (the runner uses the project's `dataset\intents.json`):
```powershell
python evaluation\runner.py --provider rule-based
```
Boots the real app in-process on a throw-away SQLite DB. Recorded: **38/40 (95.0%)**, 0 hard constraint violations, 2.15 tool calls/intent avg, about 100 ms/intent, no LLM cost. Report: `evaluation\reports\latest_rule-based.md`. The 2 misses: #20 (planner miss) and #34 (infeasible in the dataset). This provider is a deterministic planner, **not an LLM**, and was written with these intents in view, so it is not evidence of Gemini or hidden-test performance.
Gemini evaluation (costs quota; needs the key in the environment/`backend\.env`):
```powershell
python evaluation\runner.py --provider gemini
python evaluation\runner.py --provider gemini --base-url https://YOUR-BACKEND.onrender.com
```
Recorded: **NOT RUN**; `evaluation\reports\latest_gemini.md` says so. It is overwritten only by a real run. Use `--limit 5` for a cheap first try. Never copy numbers into docs that the runner did not print.
Common errors: missing dataset (run the download script); `GEMINI_API_KEY` not set; run from the project root, not `backend`.

## G. Browser end-to-end test
Needs the backend with `LLM_PROVIDER=rule-based` (default in `.env.local.example`) and the frontend dev server running, plus Playwright (not part of `package.json`; install without saving). From the project root:
```powershell
cd frontend
npm install --no-save playwright
npx playwright install chromium
cd ..
$env:NODE_PATH = (Resolve-Path frontend\node_modules).Path
$env:WEB = "http://localhost:3000"
node scripts\e2e_ui.js
```
Expected (recorded on Linux): `PASS: signup, chat, preview, confirm, tracking page` then `PASS: mobile chat renders; page errors: []`. On failure it prints `FAIL <message>` and exits 1.
The test signs up a new random user each run and places one order in your local DB.
Common errors: `Cannot find module 'playwright'` (NODE_PATH not set in this terminal); timeout at "Order preview" (backend not running, wrong `PORT`, or Gemini selected and slow/failing; use rule-based); CORS (use `localhost`).
