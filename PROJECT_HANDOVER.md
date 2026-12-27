# Twiggy Genie · Maintainer handover

[Twiggy Genie](README.md) · [Quick start](QUICK_START.md) · [Architecture](ARCHITECTURE.md) · [Testing](docs/TESTING_GUIDE.md) · [Live demo](https://twiggy-genie-api-p2kt.onrender.com/)

**Start here when taking over the project.** The public demo runs Next.js and FastAPI on one Render web service backed by Neon PostgreSQL. It uses a rule-based planner, a simulated order lifecycle and no real payments.

## First ten minutes

1. Open [readiness](https://twiggy-genie-api-p2kt.onrender.com/ready) and look for `ready`. Then use the [demo script](docs/DEMO.md) with a fictional account.
2. Search for paneer, request a preview and change the quantity. Check that the total updates and the browser restores the conversation after visiting Browse.
3. Read the [checkout sequence](ARCHITECTURE.md#who-can-place-an-order) before changing chat or cart behavior.
4. Follow the [testing guide](docs/TESTING_GUIDE.md) before deploying. Use a disposable database for tests that place orders.

## Where to make changes

| Change | Start here | Check before merging |
| --- | --- | --- |
| Search results or prices | [Catalog](backend/app/services/catalog.py) · [ETA](backend/app/services/eta.py) | A restaurant name cannot substitute for the requested dish. Check totals with delivery. |
| Natural language | [Planner](backend/app/agents/rule_based.py) · [Policy](backend/app/agents/policy.py) | Searches leave carts untouched. Edits never confirm an order. |
| Model integration | [Gemini provider](backend/app/agents/gemini.py) · [Runtime](backend/app/agents/runtime.py) | Keep placement and cancellation outside provider control. Record model results separately. |
| Checkout | [Cart](backend/app/services/cart.py) · [Orders](backend/app/services/orders.py) | Test stale, reused, cross-user and high-value confirmations. |
| Browser behavior | [Pages](frontend/app) · [Hooks](frontend/hooks) | Try reloads, slow requests, switching restaurants and expired sessions. |
| Hosting | [Blueprint](render.yaml) · [Startup](backend/scripts/start.sh) · [Routing](frontend/next.config.mjs) | Verify the website, database and chat separately. |

## Release evidence

| Milestone | What changed |
| --- | --- |
| [7788710](https://github.com/rishabhdkmjha/twiggy-genie/commit/7788710) | Batched catalog imports and combined the web app and API on Render. |
| [02b7f26](https://github.com/rishabhdkmjha/twiggy-genie/commit/02b7f26) | Improved dish matching, transcript restoration, cart replacement and profile loading. The backend run passed 87 tests and skipped the PostgreSQL-only case. The frontend production build passed. |
| [Recorded evaluation](evaluation/reports/latest_rule-based.md) | The earlier rule-based run completed 35 of 40 cases. It predates the latest matching changes. |

The hosted check covered the main pages, a synthetic profile, search, a saved transcript, cart replacement and preview invalidation. It stopped before order placement. The [audit](docs/FINAL_AUDIT.md) separates that evidence from earlier local tests.

## Operational notes

- **Data.** Keep the organizer files under `dataset/` outside Git. Startup applies Alembic migrations and imports the menu if counts are incomplete. Never point a test run at the hosted customer database.
- **Credentials.** Keep `DATABASE_URL` and optional `GEMINI_API_KEY` in private backend settings. Never put personal information into demo profiles, tool traces or screenshots.
- **Reliability.** A sleeping instance can delay the first response. Check `/health` and `/ready` separately. Use order history after a stream interruption.
- **Scaling.** Keep one API worker until the in-memory event bus has a shared replacement. Review request quotas and concurrent conversation updates before widening access.

## Next work by priority

1. Update the [browser test](scripts/e2e_ui.js) to select the new city dropdown. Recheck mobile navigation and the restaurant replacement prompt.
2. Test unseen requests, including negative instructions and unavailable dishes. Keep the original evaluation as a baseline.
3. If enabling Gemini, verify a single model call, tool execution, cost and latency before running a full evaluation. The [provider status](evaluation/reports/latest_gemini.md) records the evidence available today.

[Release guide](docs/DEPLOYMENT.md) · [Requirements](docs/REQUIREMENTS_MATRIX.md) · [Original handover](https://github.com/rishabhdkmjha/twiggy-genie/blob/49ff5c76a07fd6296f127c35439a7928fde02d42/PROJECT_HANDOVER.md)
