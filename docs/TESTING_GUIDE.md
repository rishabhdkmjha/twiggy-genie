# Twiggy Genie · Testing guide

[README](../README.md) · [Windows setup](WINDOWS_SETUP_GUIDE.md) · [Release checklist](DEPLOYMENT.md#release-acceptance) · [Evidence](FINAL_AUDIT.md)

**Choose the check that answers your question.** A passing API health check says the process is responding. A successful checkout test also exercises the menu, user identity, cart and confirmation record.

| What changed? | Start with |
| --- | --- |
| Import, search or dietary filters | [Foundation](../backend/tests/test_foundation.py) and [guardrail tests](../backend/tests/test_guardrails.py) |
| Chat, tool arguments or confirmation | [Agent](../backend/tests/test_agent.py), [MCP](../backend/tests/test_mcp.py) and [order tests](../backend/tests/test_orders.py) |
| Layout, navigation or loading states | [Frontend build](#frontend-build) and [manual walkthrough](#manual-walkthrough) |
| Locking or checkout transactions | [PostgreSQL concurrency](#postgresql-concurrency) |
| Model provider | [Gemini checks](#optional-gemini-checks) and [evaluation](#reproduce-the-evaluation) |

## Local backend suite

Complete [local setup](../README.md#run-locally) first. Run from the repository root with the virtual environment activated. On Windows you can substitute `.\.venv\Scripts\python.exe` for `python` in root-level commands.

```bash
python -m pytest backend/tests -q -rs
```

Tests use a temporary SQLite database by default. Some start a real HTTP server on loopback. If catalog-dependent tests skip, check that `dataset/restaurants.json` and `dataset/dishes.json` exist. If `TEST_POSTGRES_URL` is set, the suite can also write to that database.

For a focused check of the dish-matching and transcript regressions, run the following.

```bash
python -m pytest backend/tests/test_agent.py -q -k "search_only or persists_state"
```

**Reference run** · Release `02b7f26` passed 87 tests with one PostgreSQL-only skip. Use the current output and skip reasons when reporting a new run.

## Frontend build

Run these commands in `frontend`. The lint script performs TypeScript checking. Stop the development server first if both builds would use the same `.next` directory.

```bash
npm ci
npm run lint
npm run build
```

To check the combined Render configuration, set `TWIGGY_COMBINED=1` before building. In PowerShell use `$env:TWIGGY_COMBINED = "1"` in a separate terminal. Verify that the browser sends requests to the web origin on the hosted site.

## Manual walkthrough

Use a fresh **local** fictional account with a Delhi vegetarian profile and no budget override. This walkthrough includes a simulated order.

| Action | Expected observation |
| --- | --- |
| Sign up and visit Profile | The city dropdown includes Delhi. Saved values load before editing is possible. |
| Ask `Show me veg biryani under 300` | With the current Delhi menu, no matching dish is available. An unrelated chicken roll must never appear as the answer. |
| Ask `Show me paneer` | The reply lists restaurant names and prices. The cart stays empty. |
| Ask `Order a paneer dish`, then `Make it two` | A preview displays the new quantity, fee and total. No order exists yet. |
| Visit Browse, enter `4.1` for minimum rating, open a menu and go back | Decimal ratings work and the search filters remain populated. |
| Return to Genie in the same tab | Messages reappear. Confirm is available only for an active preview. |
| Edit the quantity in Cart and return to chat | The previous preview cannot be confirmed. |
| Choose a dish from another restaurant | Keeping the cart preserves the old items. Explicit replacement starts a new cart. |
| Preview and confirm once in Cart | One simulated order appears in Orders. Check the timeline. |
| Repeat at 390 px width | Navigation, message input and confirmation controls remain reachable. |

> [!IMPORTANT]
> The [existing Playwright script](../scripts/e2e_ui.js) still targets a text input for City and an unnamed diet selector. Signup now has two dropdowns. Use the manual steps above until those selectors are updated. The older recorded browser run predates this change.

## PostgreSQL concurrency

Use a **dedicated disposable database**. The [race test](../backend/tests/test_postgres_concurrency.py) creates a profile, a cart and an order. Keep production credentials out of this terminal.

Set `TEST_POSTGRES_URL` privately to the test database. In PowerShell, start at the project root and run the following.

```powershell
if (-not $env:TEST_POSTGRES_URL) { throw "Set a disposable PostgreSQL test URL first." }
$env:DATABASE_URL = $env:TEST_POSTGRES_URL
Set-Location backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe scripts\ensure_dataset.py
..\.venv\Scripts\python.exe -m pytest tests/test_postgres_concurrency.py -q
```

Eight concurrent attempts share one confirmation. Expect exactly one order and seven `CONFIRMATION_USED` responses. Close the terminal afterwards to discard its environment overrides.

## MCP and streaming

1. Follow the [token example](../README.md#connect-an-mcp-client), replacing the origin with `http://localhost:8000` for a local test.
2. Select Streamable HTTP and configure the bearer header. List exactly eight tools.
3. Search for paneer, use a returned ID to add a dish, and inspect the cart through REST with the same token.
4. Verify that a second profile sees a separate cart. Keep test tokens private.
5. Check the [streaming tests](../backend/tests/test_memory_and_live.py). Chat ends a successful turn with `done`. Order status uses a separate `/api/events` stream.

## Reproduce the evaluation

From the repository root with the virtual environment active, run the following.

```bash
python evaluation/runner.py --provider rule-based
```

The runner starts a temporary SQLite app, calls MCP over HTTP and checks results through REST. It writes a timestamped JSON file and replaces the provider's `latest_*.md`. Preserve any report you need before rerunning. Compare the [recorded sample results](../evaluation/reports/latest_rule-based.md) against the same profiles and scoring criteria.

## Optional Gemini checks

Model calls can incur charges. Configure `GEMINI_API_KEY` and `GEMINI_MODEL` privately in the process environment. Start with one case and inspect tool arguments and usage.

```bash
python backend/scripts/check_gemini.py
python evaluation/runner.py --provider gemini --limit 1
```

For a local API already running on port 8000, add `--e2e http://localhost:8000` to the first command. The runner's `--base-url` option points its local planner at a remote commerce API. To test the hosted planner itself, send a request through `POST /api/chat` on a deployment configured for that provider.

[Gemini status](../evaluation/reports/latest_gemini.md) · [Known limitations](FINAL_AUDIT.md#remaining-work)
