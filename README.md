# Twiggy Genie

> Start with the [PowerShell setup and deployment checklist](docs/DEPLOYMENT.md). Read the [engineering audit](docs/FINAL_AUDIT.md), [actual test output](docs/TEST_RESULTS.txt) and [demo plan](docs/DEMO.md). Earlier reports describe prior builds.

AI food ordering for the **India AI Open, Round 2 (AI Engineer)**. Discover restaurants, search dishes, manage a cart,
preview, confirm and track orders by chatting, either in the Genie web app or from any MCP client (Claude Desktop,
Cursor, MCP Inspector). The agent uses the same MCP endpoint as external clients. Browser controls also use REST.

> **Honest status (read first).** Local verification only. **Not done / not verified:**
> nothing is deployed yet (no Neon/Render/Vercel accounts were available), and the Gemini agent has **never been run
> against the live Gemini API** (no key was available). Evaluation numbers below are for a deterministic rule-based
> planner, not an LLM. See [Known limitations](#known-limitations) and [Feature status](#feature-status).

## Architecture

```
Genie web (Next.js, Vercel) ──REST + SSE──►  FastAPI (Render) ──► services/ ──► Neon PostgreSQL
External MCP clients ──Streamable HTTP /mcp──►  (same process)        ▲
Genie agent (runtime + provider) ──MCP over HTTP, user's own token────┘
```
Details, flows and the confirmation/guardrail design: [ARCHITECTURE.md](ARCHITECTURE.md).

## Stack
Python 3.12+, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, PostgreSQL (SQLite for tests), official MCP Python SDK
(`mcp` **1.x**, pinned `<2`: the 2.x line renamed FastMCP/changed APIs), Gemini via `google-genai` behind a
provider interface, Next.js 15 / React 19 / TypeScript / Tailwind.

## Setup
```bash
# 1. dataset (kept out of git)
python scripts/download_dataset.py            # downloads + extracts into ./dataset (or pass a local zip path)
# 2. backend
cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cp ../.env.example .env                       # edit DATABASE_URL / GEMINI_API_KEY
alembic upgrade head                          # create schema
python scripts/import_dataset.py              # idempotent import (120 restaurants, 3000 dishes)
uvicorn app.main:app --port 8000              # REST /docs, MCP at /mcp
# 3. frontend
cd ../frontend && cp .env.example .env.local && npm install && npm run dev
```
Default `DATABASE_URL` is a local SQLite file; for PostgreSQL use `postgresql://user:pw@host/db`.
Full stack in containers: `docker compose up --build`.

### Environment variables
| Var | Purpose |
|---|---|
| `DATABASE_URL` | SQLAlchemy URL (`postgres://` and `postgresql://` accepted; Neon needs `?sslmode=require`) |
| `LLM_PROVIDER` | `gemini` (default) or `rule-based` (offline planner, not an LLM) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | **Required for the real agent.** Model default `gemini-3.8-flash` (example only, verify availability with your account) |
| `CORS_ORIGINS` | Comma-separated frontend origins |
| `MCP_INTERNAL_URL` | Where the agent reaches `/mcp` (default `http://127.0.0.1:$PORT/mcp`) |
| `CONFIRMATION_TTL_SECONDS` (600), `HIGH_VALUE_THRESHOLD` (2000), `SIM_SPEED` (10) | Business tunables |
| `LLM_PRICE_IN_PER_M`, `LLM_PRICE_OUT_PER_M` | Optional, to convert token counts to cost in eval reports |
| `NEXT_PUBLIC_API_URL` | Frontend → backend URL |

Keep secrets in backend settings only. Use LLM_PROVIDER=rule-based for a key-free demo. GET /ready checks catalog counts, GET /health checks liveness.

## API
Interactive docs at `/docs`. Auth is `Authorization: Bearer <token>`.
`POST /api/auth/register|login|logout` · `GET|PUT /api/profile` · **`POST /api/eval/token`** ·
`GET /api/restaurants` (filters: query, cuisine, max_price, min_rating, max_eta_minutes, city, min/max_spice, include_closed) ·
`GET /api/restaurants/{id}/menu` · `GET /api/cart` · `POST /api/cart/items` · `DELETE /api/cart/items/{dish}` · `DELETE /api/cart` ·
`POST /api/orders/preview` · `POST /api/orders` · `GET /api/orders[/{id}]` · `POST /api/orders/{id}/cancel` ·
`POST /api/chat` (SSE) · `GET /api/chat/{id}` · `GET /api/events` (SSE order pushes) · `GET /health`.

## MCP: connect an external client
Endpoint: `https://<backend-host>/mcp` (Streamable HTTP, stateless, JSON responses). Per-user bearer token required.

**Get a test token** (fresh user each call, no signup):
```bash
curl -s -X POST https://<backend-host>/api/eval/token -H 'content-type: application/json' \
  -d '{"profile":{"diet":"veg","allergens":["peanuts"],"city":"Delhi","budget":500}}'
# -> {"token":"tg_..."}
```
Or sign up in the web app / `POST /api/auth/register` and use the returned token.

**MCP Inspector:** `npx @modelcontextprotocol/inspector` → transport *Streamable HTTP*, URL `…/mcp`, add header
`Authorization: Bearer tg_…` → *List tools* → call tools.
**Claude Desktop / Cursor** (via `mcp-remote`):
```json
{"mcpServers":{"twiggy":{"command":"npx","args":["-y","mcp-remote","https://<backend-host>/mcp","--header","Authorization:Bearer tg_..."]}}}
```
Tools (exact names): `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`,
`track_order`, `cancel_order`. Each has a description, typed input schema and typed output schema. Errors come back as
`isError` results whose text contains JSON `{"code","message","details"}`.

Example flow:
```
search_restaurants {"query":"paneer","max_price":300,"min_spice":2}
add_to_cart        {"dish_id":"D0076","quantity":2}
preview_order      {}                          -> {"confirmation_id":"cf_...","total":...}
place_order        {"confirmation_id":"cf_..."}  (only after the user confirms)
track_order        {"order_id":"..."}
```
`add_to_cart` extras: `replace=true` sets the quantity (0 removes); `clear_existing=true` starts a new cart from another
restaurant; `max_total` is an explicit user budget. Orders above ₹2000 need `confirm_high_value=true` on `place_order`.

## Tests
```bash
cd backend && pytest                                   # SQLite tests plus an optional Postgres race test
TEST_POSTGRES_URL=postgresql://... pytest tests/test_postgres_concurrency.py   # 8 parallel place_order -> exactly 1 order
cd ../frontend && npx tsc --noEmit && npm run build
```
Deterministic suite covers: import idempotency/malformed data, auth + hashing + revocation, eval-token contract, every
guardrail (allergen ×7 tokens, unknown/uncertain allergen, 4 diets, closed restaurant, budget incl. delivery fee,
>₹2000), confirmation (invalid, expired, reused, other user, cart changed, superseded, profile changed, DB-tampered
cart), user isolation (REST and MCP), order lifecycle + simulator + invalid transitions + cancellation, prompt-injection
neutralisation, the 8 MCP tools through the **official MCP client over real HTTP**, and the agent runtime gates (including
order-status SSE push, "my usual" from real history, and a deliberately hostile scripted model that tries to place an order and to lie about it).

## Evaluation (M6)
Two separate things:
1. **Deterministic backend tests**: above, no LLM.
2. **Agent evaluation over all 40 sample intents** (`evaluation/runner.py`). Outcomes are checked through the public REST
   API against an independent diet/allergen oracle, not backend code or the agent's own words.
```bash
python evaluation/runner.py --provider rule-based        # offline, reproducible
GEMINI_API_KEY=... python evaluation/runner.py --provider gemini
python evaluation/runner.py --provider gemini --base-url https://<deployed-backend>
```
Metrics: task success, hard constraint violations, avg tool calls, avg latency, token cost (priced only if you set the
price env vars). Reports: `evaluation/reports/`.

### Local evidence

87 pytest cases passed including the PostgreSQL race. TypeScript and the Next.js production build passed. See [full output](docs/TEST_RESULTS.txt).

[Rule-based evaluation](evaluation/reports/latest_rule-based.md) scored **35/40** across 13 distinct prompts. The runner detected zero hard violations, averaging 1.85 tool calls and 472.9 ms per intent. No paid model calls. This stricter run checks specific dish names, quantity, ETA, spice, and high-value previews on applicable samples. All five misses count. See the audit for availability details. **No live Gemini score.**

## Security model (summary)
Diet, allergen, budget, open/closed, ownership and confirmation checks live in `backend/app/services/` and apply equally to
REST, MCP and the agent. The agent cannot call `place_order` (hidden from the model, blocked if attempted); the runtime
places orders only after a deterministic explicit-confirmation check of the latest preview, and a second confirmation above
₹2000. Restaurant text is sanitised and treated as data. See ARCHITECTURE.md.

## Deployment

Use [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). The ZIP excludes the dataset, credentials, dependencies, generated builds and Git metadata. Local setup downloads the organiser files. Keep one API worker for in-memory live events. No hosted endpoint has been verified.

## Known limitations
- **Not deployed**; no live URLs exist. Deployment configs are untested on the real providers.
- **Gemini integration unverified live** (`app/agents/gemini.py`); schema conversion and request building are implemented but
  only the provider-independent runtime is covered by tests. Free-tier limits for Gemini were not verifiable from its docs.
- Streaming is event-level (tool calls and results stream as they happen); the final reply text arrives as one chunk, not token-by-token.
- Chat history is persisted server-side, but the web UI does not reload past conversations on refresh.
- Unrecognised allergens (e.g. sesame, fish) cannot be verified against the dataset, so ordering is blocked for such users (fail-closed by design).
- Cross-city orders (restaurant not in the profile city) are allowed, since the organisers' tests use fixed ids such as D0001 with arbitrary profile cities; their ETA is estimated as if delivered inside the restaurant's city and the cart shows a warning.
- Dataset `open_hours` are informational; only `is_open` blocks orders (per the dataset README).
- Limited Hinglish quantities and budget phrases work offline. No voice, shared cart or broad contextual ranking.
- G2 ("my usual") works from real order history only (tested with the rule-based planner; with Gemini it relies on the model using `recent_orders` from server context, untested live). G3 order-status SSE push is tested (all 4 transitions delivered).
- No rate limiting on auth endpoints.

## Feature status
See [current audit](docs/FINAL_AUDIT.md).

## AI usage log
Original handover credits Claude Code. Codex assisted with this revision, including code changes, test execution and documentation. The offline provider is a deterministic planner. Review the diff and demo the parts you can explain.
