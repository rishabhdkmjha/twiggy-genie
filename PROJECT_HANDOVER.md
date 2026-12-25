> Historical document from the original ZIP. For this release use [deployment](docs/DEPLOYMENT.md) and [audit](docs/FINAL_AUDIT.md). Previous counts and setup assumptions may be obsolete.

# Twiggy Genie: project handover

Status date: 2026-12-24. Built for India AI Open Round 2 (AI Engineer track). **Production deployment: NOT DONE. Gemini evaluation: NOT RUN.** Start with `QUICK_START.md`.

## 1. Overview
Three components in one repository:
1. **Twiggy Commerce API** (FastAPI + PostgreSQL/SQLite): users, restaurant search, cart, order preview/placement, lifecycle simulator, SSE events.
2. **Twiggy MCP server** (official MCP Python SDK, Streamable HTTP at `/mcp`, same process): `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
3. **Genie web app** (Next.js): chat agent that reaches the backend only through the MCP tools, with confirmation gating and visible tool traces.
REST, MCP tools and the agent all call the same service layer (`backend/app/services`).

## 2. Repository structure
```
QUICK_START.md  PROJECT_HANDOVER.md  README.md  ARCHITECTURE.md
render.yaml  docker-compose.yml  .env.example  .gitignore
backend/
  app/            main.py, api/ (REST, chat SSE), mcp/server.py, agents/ (runtime, gemini, rule_based, policy),
                  services/ (catalog, cart, orders, guardrails, allergens, lifecycle, eta, importer...),
                  models/, schemas/, security/, core/
  migrations/     Alembic (0001_initial_schema, 0002_conversations)
  scripts/        start.sh, ensure_dataset.py, import_dataset.py, check_gemini.py
  tests/          8 test files (pytest)
  Dockerfile  requirements.txt  alembic.ini  pytest.ini  .env.local.example
frontend/         Next.js 15 app (app/, components/, hooks/, lib/), vercel.json, package.json
evaluation/       runner.py, metrics.py, reports/
scripts/          download_dataset.py, e2e_ui.js, windows/start-backend.ps1
dataset/          empty in git (.gitkeep); filled by scripts/download_dataset.py
docs/             DEPLOYMENT.md, FINAL_AUDIT.md, WINDOWS_SETUP_GUIDE.md, TESTING_GUIDE.md,
                  REQUIREMENTS_MATRIX.md (older), PHASE1_ANALYSIS_AND_PLAN.md (older)
```
`docs/FINAL_AUDIT.md` supersedes the older matrix where they differ.

## 3. Technology stack
Python 3.12 (Render) / FastAPI / SQLAlchemy 2 / Pydantic v2 / Alembic / argon2 / MCP SDK (`mcp>=1.9,<2`) / `google-genai` (Gemini) / PostgreSQL (Neon) or SQLite locally / Next.js 15 + React 19 + Tailwind + TypeScript / Render (backend), Vercel (frontend).

## 4. Mandatory requirements (implemented, locally verified)
- **M1** auth/profiles and `POST /api/eval/token` returning `{"token": ...}`.
- **M2** commerce API: search, cart, ETA = prep + distance, lifecycle simulator, closed restaurants refuse orders.
- **M3** MCP server; `place_order` needs a valid, expiring (10 min), single-use, user-bound, cart-bound confirmation id.
- **M4** Genie agent over the MCP tools: multi-turn, clarification, confirmation, tool traces.
- **M5** guardrails in backend code: allergens, diet, budget, over-Rs.2000 re-confirmation, prompt injection, user isolation, order integrity.
- **M6** reproducible evaluation runner for the 40 intents.
- **G1** SSE streaming, **G2** preference memory ("my usual"), **G3** live order tracking: implemented, locally verified.
Per-requirement evidence and status classes: `docs/FINAL_AUDIT.md`. Bonus features (Hinglish, voice, group ordering, contextual recommendations): **not implemented**.

## 5. Test results (recorded in the build workspace, Linux, 2026-12-24)
| Check | Result |
|---|---|
| Backend tests (`pytest` in `backend`) | **77 passed, 1 skipped** |
| PostgreSQL race test (8 parallel `place_order`) | **passed** (exactly 1 order) |
| Frontend type check (`npx tsc --noEmit`) | **clean** |
| Frontend production build (`npm run build`) | **successful** (11 routes) |
| Browser end-to-end test (`scripts/e2e_ui.js`) | **passed** |
| Deterministic evaluation (rule-based planner, not an LLM) | **38/40**, 0 hard violations |
| Gemini evaluation | **NOT RUN** |
| Live Gemini calls (`check_gemini.py`) | **NOT RUN** |
| Production deployment | **NOT DONE** |
| Run on real Windows | **NOT DONE** |
The 38/40 comes from a planner written with these intents in view; it shows the pipeline and guardrails work, not how an LLM or hidden tests will score. Misses: #20 (planner), #34 (infeasible in dataset).

## 6. Known limitations
- No live Gemini verification; the default model `gemini-3.8-flash` is unconfirmed for your key (fallback `gemini-3.5-flash-lite`). Free-tier Gemini limits were not documented on the pages read.
- Nothing deployed: Neon, Render, Vercel, remote `/mcp` unverified. Render free tier sleeps after 15 min (about 1 min wake); an uptime monitor mitigates this.
- No rate limiting on auth endpoints. Chat final reply arrives as one chunk (events stream, text is not token-streamed). UI does not reload old conversations after refresh.
- The dataset's 40 intents are 8 distinct requests; some are infeasible in the data (e.g. "Spice House 7" does not exist).
- Simulated delivery: order progress is a time-based simulator, not a real courier.

## 7. Pending external integrations (yours to do)
Gemini API key (Google AI Studio), Neon database, GitHub repo, Render service, Vercel project, UptimeRobot monitor on `/health`. Enter secrets only in those platforms' dashboards or in your local `backend\.env`.

## 8. Environment variable names
Backend: `DATABASE_URL`, `GEMINI_API_KEY`, `LLM_PROVIDER` (`gemini` or `rule-based`), `GEMINI_MODEL`, `CORS_ORIGINS`, `DATASET_DIR`, `PYTHON_VERSION` (Render), `PORT` (set by Render), optional `MCP_INTERNAL_URL`, `CONFIRMATION_TTL_SECONDS`, `HIGH_VALUE_THRESHOLD`, `SIM_SPEED`, `LLM_PRICE_IN_PER_M`, `LLM_PRICE_OUT_PER_M`. Frontend: `NEXT_PUBLIC_API_URL`. Testing only: `TEST_POSTGRES_URL`, `WEB`.

## 9. Run locally
See `QUICK_START.md` (short) and `docs/WINDOWS_SETUP_GUIDE.md` (detailed): create `.venv`, `pip install -r backend\requirements.txt`, copy `backend\.env.local.example` to `backend\.env`, `python scripts\download_dataset.py`, run `scripts\windows\start-backend.ps1`, then `npm install` and `npm run dev` in `frontend`; open http://localhost:3000.

## 10. Deploy
Follow `docs/DEPLOYMENT.md` in order: Neon (direct connection string, pooling off), `alembic upgrade head` + import, GitHub push, Render Blueprint (`render.yaml`: build `pip install -r backend/requirements.txt`, start `bash backend/scripts/start.sh`, health check `/health`), env vars, Vercel (Root Directory `frontend`, `NEXT_PUBLIC_API_URL`), then set `CORS_ORIGINS` to the Vercel URL, verify `/health`, `/api/eval/token`, `/mcp`, then add UptimeRobot on `https://YOUR-BACKEND.onrender.com/health`.

## 11. Evaluate
`python evaluation\runner.py --provider rule-based` (works offline). After you have a key: `python evaluation\runner.py --provider gemini [--base-url https://YOUR-BACKEND.onrender.com]`. Details: `docs/TESTING_GUIDE.md` section F. Report only numbers the runner prints.
