<div align="center">

# Twiggy Genie

**Find a dish, check the full price, and confirm a simulated order in chat.**

[**Try the live demo**](https://twiggy-genie-api-p2kt.onrender.com/) · [Explore the API](https://twiggy-genie-api-p2kt.onrender.com/docs) · [Connect an MCP client](#connect-an-mcp-client) · [Run locally](#run-locally)

**6 cities** &nbsp;·&nbsp; **120 restaurants** &nbsp;·&nbsp; **3,000 dishes** &nbsp;·&nbsp; **8 MCP tools**

*India AI Open · Round 2 · AI Engineer*

</div>

Twiggy Genie is a food-ordering assistant built around one question. **How much can an agent do before it needs your permission?** Genie can search menus, check dietary preferences, edit a cart and calculate delivery costs. You review the total and decide whether to place the order.

The web app and external clients use the same ordering rules. You can start in chat, switch to the menu to compare dishes, and return to your conversation in the same browser tab.

> [!NOTE]
> The public demo uses a **rule-based planner** and simulated delivery. No money changes hands and no food is dispatched. Gemini is an optional provider. The free Render instance may take a minute to wake up.

## Try it in two minutes

1. [Create a demo account](https://twiggy-genie-api-p2kt.onrender.com/signup) with a fictional email and a unique test password. Choose **Delhi** and **veg** to follow the example. Use fictional details throughout.
2. Ask **“Show me paneer”** to compare restaurants, prices and delivery estimates. Browsing leaves your cart unchanged.
3. Say **“Order a paneer dish”** to see the full cost. Try **“Make it two”** to get a revised preview.
4. Review the latest total. Choose **Confirm order** to start the simulation, or **Change** to keep editing. Open **Orders** to follow the delivery.

<table>
<tr><th align="left">Example from the live demo</th><th align="right">Amount</th></tr>
<tr><td>1 × Chilli Paneer · Royal Point 3</td><td align="right">₹184</td></tr>
<tr><td>Delivery to Delhi · Estimated arrival in 49 min</td><td align="right">₹29</td></tr>
<tr><td><strong>Total awaiting confirmation</strong></td><td align="right"><strong>₹213</strong></td></tr>
</table>

The menu, delivery fee and ETA depend on your profile and restaurant. The catalog covers Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune.

## What happens before checkout

| Situation | How Genie responds |
| --- | --- |
| A dish conflicts with your saved diet or allergens | Search filters it out. The server checks again when you edit the cart and place an order. |
| You set a spending limit | The cart checks the total including delivery. Search prices are per dish. |
| You pick another restaurant | The web app asks before replacing your existing cart. |
| You change your cart or profile | The previous preview becomes invalid. A fresh preview is required. |
| You confirm twice | A preview can be used only once and expires after 10 minutes. Orders above ₹2,000 require a second explicit confirmation in chat. |
| You change your mind after checkout | Cancellation is available while the order is `PLACED` or `ACCEPTED`. |

Menu data cannot establish kitchen cross-contact. Genie blocks ordering when it cannot verify a saved allergen against the catalog.

## How it works

```mermaid
flowchart TD
    A["Browser"] -->|"HTTPS"| B["Next.js web app"]
    B -->|"REST and server-sent events"| C["FastAPI"]
    C -->|"Chat"| D["Genie runtime and planner"]
    D -->|"User-scoped tool calls"| E["MCP server"]
    F["External MCP client"] -->|"Streamable HTTP via /mcp"| B
    B -->|"/mcp"| E
    C -->|"Browse and checkout"| G["Catalog, cart and order services"]
    E --> G
    G --> H[("PostgreSQL on Neon")]
```

**Next.js 15, React 19, TypeScript and Tailwind CSS** power the web interface. **Python, FastAPI, SQLAlchemy and Alembic** handle the API, data and migrations. The [Render blueprint](render.yaml) runs Next.js and FastAPI together on one free web service. Next.js forwards API and MCP traffic to FastAPI over loopback.

The chat runtime calls the same **Model Context Protocol (MCP)** tools available to external clients. The planner can request a preview. The runtime keeps the confirmation ID, checks the user's reply and handles placement. The server independently verifies ownership, expiry and the cart contents.

### Live endpoints

| Link | What to expect |
| --- | --- |
| [Web app](https://twiggy-genie-api-p2kt.onrender.com/) | Sign in or create a demo account |
| [Swagger UI](https://twiggy-genie-api-p2kt.onrender.com/docs) · [OpenAPI schema](https://twiggy-genie-api-p2kt.onrender.com/openapi.json) | Explore REST endpoints and request formats |
| [Health](https://twiggy-genie-api-p2kt.onrender.com/health) | `{"status":"ok"}` when the API responds |
| [Readiness](https://twiggy-genie-api-p2kt.onrender.com/ready) | `{"status":"ready"}` when the database and catalog are available |
| [MCP endpoint](https://twiggy-genie-api-p2kt.onrender.com/mcp) | Requires a bearer token. A browser visit without one returns HTTP 401. |

Use `https://twiggy-genie-api-p2kt.onrender.com` as the base URL. The path `/api` is a prefix for routes such as `/api/restaurants`. Opening `/api` by itself returns HTTP 404.

## Connect an MCP client

Choose **Streamable HTTP** and use `https://twiggy-genie-api-p2kt.onrender.com/mcp`. Each client acts on behalf of one user.

<details>
<summary><strong>Get a demo token and run your first search</strong></summary>

This PowerShell example creates a fresh test profile and keeps its token in memory.

```powershell
$base = "https://twiggy-genie-api-p2kt.onrender.com"
$body = '{"profile":{"diet":"veg","city":"Delhi","allergens":[],"budget":500}}'
$session = Invoke-RestMethod -Method Post -Uri "$base/api/eval/token" -ContentType "application/json" -Body $body
$headers = @{ Authorization = "Bearer $($session.token)" }
Invoke-RestMethod -Uri "$base/api/restaurants?query=paneer&max_price=300" -Headers $headers
```

To use MCP Inspector, run `npx @modelcontextprotocol/inspector`. Configure the endpoint above and set the `Authorization` header to `Bearer <token>` using the value of `$session.token`. Select **List Tools**. Keep tokens out of Git, screenshots and shared configuration.

</details>

| Task | Tools |
| --- | --- |
| Discover | `search_restaurants`, `get_menu` |
| Build a cart | `add_to_cart`, `view_cart` |
| Check out | `preview_order`, `place_order` |
| Follow up | `track_order`, `cancel_order` |

Start with `search_restaurants` and `{"query":"paneer","dish_only":true,"max_price":300}`. Use a returned dish ID for `add_to_cart`. Show the user the result of `preview_order` before calling `place_order` with the latest confirmation ID. For totals above ₹2,000, obtain a second confirmation before sending `confirm_high_value=true`.

## Run locally

Use **Python 3.12**, **Node.js 22**, npm and Git. The commands below use SQLite and the rule-based planner. No Gemini key or hosted database is needed. The first run downloads the competition dataset.

```bash
git clone https://github.com/rishabhdkmjha/twiggy-genie.git
cd twiggy-genie
```

<details open>
<summary><strong>Terminal 1 · Windows PowerShell</strong></summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
$env:LLM_PROVIDER = "rule-based"
$env:DATABASE_URL = "sqlite:///./twiggy.db"
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe scripts\ensure_dataset.py
..\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

</details>

<details>
<summary><strong>Terminal 1 · macOS or Linux</strong></summary>

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
export LLM_PROVIDER=rule-based
export DATABASE_URL=sqlite:///./twiggy.db
cd backend
python -m alembic upgrade head
python scripts/ensure_dataset.py
python -m uvicorn app.main:app --port 8000
```

</details>

**Terminal 2** · Start in the repository root and keep Terminal 1 running.

```bash
cd frontend
npm ci
npm run dev
```

Open **[localhost:3000](http://localhost:3000)** for the app. Port 8000 serves [API docs](http://localhost:8000/docs) and [readiness](http://localhost:8000/ready). If the dataset download fails, run `python scripts/download_dataset.py <path-to-official-zip>` from the repository root and repeat the import step.

<details>
<summary><strong>Configuration and deployment</strong></summary>

Set backend variables in `backend/.env` or your hosting environment. Keep credentials out of frontend variables and version control.

| Variable | Purpose |
| --- | --- |
| `LLM_PROVIDER` | Choose `rule-based` for the demo or `gemini` for model-backed chat |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Supply a private key and a model available to your account when enabling Gemini |
| `DATABASE_URL` | SQLite locally or a PostgreSQL connection string with TLS for Neon |
| `CORS_ORIGINS`, `NEXT_PUBLIC_API_URL` | Frontend and API origins for separate deployments |
| `TWIGGY_COMBINED=1` | Enable the shared Render deployment at build time and runtime |
| `MCP_INTERNAL_URL` | Override the agent's default loopback MCP endpoint |
| `CONFIRMATION_TTL_SECONDS`, `HIGH_VALUE_THRESHOLD`, `SIM_SPEED` | Defaults are 600 seconds, ₹2,000 and 10× simulated time |

For the current hosting setup, use [render.yaml](render.yaml) and the [startup script](backend/scripts/start.sh). Supply the Neon connection string privately in Render. Keep one API worker because live event subscriptions are held in memory. The [deployment guide](docs/DEPLOYMENT.md) covers the combined service, troubleshooting and an optional separate frontend.

</details>

## Tests and evaluation

The backend suite for [release 02b7f26](https://github.com/rishabhdkmjha/twiggy-genie/commit/02b7f26) passed **87 tests**. One PostgreSQL concurrency test was skipped. The Next.js production build passed. The release was also checked against Render with a demo profile through preview and cart replacement, without placing an order.

The [recorded rule-based evaluation](evaluation/reports/latest_rule-based.md) completed **35 of 40 cases** across 13 distinct prompts. The planner was developed with those prompts in view. This earlier benchmark measures the ordering pipeline on known examples. [Gemini evaluation](evaluation/reports/latest_gemini.md) has no recorded score.

<details>
<summary><strong>Reproduce the checks</strong></summary>

From the repository root with the Python virtual environment activated and the dataset loaded, run the following commands.

```bash
python -m pytest backend/tests -q
python evaluation/runner.py --provider rule-based
cd frontend
npm run lint
npm run build
```

The [concurrency test](backend/tests/test_postgres_concurrency.py) requires `TEST_POSTGRES_URL` pointing to a dedicated, migrated PostgreSQL test database with the dataset loaded. It creates test orders. Use a disposable database.

</details>

## Documentation

| I want to… | Start here |
| --- | --- |
| Try the app or present it to a reviewer | [Quick start](QUICK_START.md) · [Four-minute demo](docs/DEMO.md) |
| Run a local copy | [Windows setup](docs/WINDOWS_SETUP_GUIDE.md) · [macOS and Linux](#run-locally) |
| Understand the design | [Architecture and checkout diagrams](ARCHITECTURE.md) · [Phase 1 decisions](docs/PHASE1_ANALYSIS_AND_PLAN.md) |
| Check the evidence | [Requirements matrix](docs/REQUIREMENTS_MATRIX.md) · [Engineering audit](docs/FINAL_AUDIT.md) |
| Reproduce results | [Testing guide](docs/TESTING_GUIDE.md) · [Rule-based report](evaluation/reports/latest_rule-based.md) · [Gemini status](evaluation/reports/latest_gemini.md) |
| Maintain or deploy the service | [Handover](PROJECT_HANDOVER.md) · [Deployment and operations](docs/DEPLOYMENT.md) |

## Explore the code

| Start here | What to look for |
| --- | --- |
| [Web pages](frontend/app) · [Hooks](frontend/hooks) | Search, chat restoration and streaming order updates |
| [Agent runtime](backend/app/agents/runtime.py) · [Planner](backend/app/agents/rule_based.py) | Tool selection, clarification and confirmation |
| [MCP server](backend/app/mcp/server.py) · [REST routes](backend/app/api/routes.py) | Two interfaces to the same commerce services |
| [Business rules](backend/app/services) · [Tests](backend/tests) | Dietary checks, pricing, order lifecycle and user isolation |
| [Architecture notes](ARCHITECTURE.md) · [Evaluation runner](evaluation/runner.py) | Design background and how outcomes are measured |

**Demo limits** · Opening hours are informational. Availability follows the dataset's `is_open` flag. Cross-city orders use estimated travel within the restaurant's city. Chat streams tool events and sends the final reply in one chunk. Auth endpoints have no rate limiting.

**Development credits** · The original project handover credits Claude Code. Codex assisted with code changes, tests, deployment and documentation.
