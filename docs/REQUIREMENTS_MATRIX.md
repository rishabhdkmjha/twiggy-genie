# Twiggy Genie · Requirements and evidence

[Twiggy Genie](../README.md) · [Quick start](../QUICK_START.md) · [Architecture](../ARCHITECTURE.md) · [Testing](../docs/TESTING_GUIDE.md) · [Live demo](https://twiggy-genie-api-p2kt.onrender.com/)

**Read across each row** to see what shipped, what verifies it and where the evidence stops. The M and G identifiers follow the project handover. This is an engineering checklist for the India AI Open Round 2 project.

## Core requirements

| ID | Capability | Implementation | Evidence and limits |
| --- | --- | --- | --- |
| Data | Import 120 restaurants and 3,000 dishes without duplicates | [Importer](../backend/app/services/importer.py) · [Startup check](../backend/scripts/ensure_dataset.py) | [Foundation suite](../backend/tests/test_foundation.py) covers counts, repeated imports and malformed rows. [Hosted readiness](https://twiggy-genie-api-p2kt.onrender.com/ready) checks minimum counts. |
| M1 | Signup, login, logout and user isolation | [Users](../backend/app/services/users.py) · [Security](../backend/app/security) | [Foundation](../backend/tests/test_foundation.py) and [order tests](../backend/tests/test_orders.py) cover tokens and ownership. |
| M1 | Fresh evaluation identity | [REST routes](../backend/app/api/routes.py) | `POST /api/eval/token` returns a bearer for a fresh profile. Both REST and MCP accept it. |
| M2 | Discover restaurants and eligible dishes | [Catalog](../backend/app/services/catalog.py) · [ETA](../backend/app/services/eta.py) | Hosted checks covered a decimal rating, a paneer search and an unavailable Delhi biryani request. |
| M2 | Cart quantities, delivery fee and budget | [Cart](../backend/app/services/cart.py) | [Guardrail tests](../backend/tests/test_guardrails.py) cover the single-restaurant rule. The hosted check exercised rejection and explicit replacement. |
| M2 | Preview, ordering, tracking and cancellation | [Orders](../backend/app/services/orders.py) · [Lifecycle](../backend/app/services/lifecycle.py) | [Order tests](../backend/tests/test_orders.py) cover checkout and transitions. Delivery is simulated. |
| M3 | Eight typed, authenticated tools over Streamable HTTP | [MCP server](../backend/app/mcp/server.py) | [Official Python client tests](../backend/tests/test_mcp.py) exercise local HTTP. Hosted chat used the internal MCP endpoint. A separate remote Inspector session remains unverified. |
| M3 · checkout | User-bound, single-use confirmation | [Order transaction](../backend/app/services/orders.py) | [Concurrency test](../backend/tests/test_postgres_concurrency.py) passed in an earlier PostgreSQL run. It was skipped in the latest release run. |
| M4 | Multi-turn planning, clarification and consent | [Runtime](../backend/app/agents/runtime.py) · [Policy](../backend/app/agents/policy.py) | [Agent tests](../backend/tests/test_agent.py) cover edits, refusals and explicit confirmation. Live Gemini performance is unknown. |
| M5 | Diet, allergens, availability, budget and high-value checks | [Guardrails](../backend/app/services/guardrails.py) | [Negative cases](../backend/tests/test_guardrails.py) and [regressions](../backend/tests/test_revision.py) exercise server checks. Menu data cannot verify cross-contact. |
| M5 | Treat restaurant descriptions as untrusted input | [Catalog](../backend/app/services/catalog.py) · [Runtime](../backend/app/agents/runtime.py) | Descriptions are sanitized and omitted from compact model results. Scripted cases cannot establish general model robustness. |
| M6 | Evaluate at least 25 cases | [Runner](../evaluation/runner.py) | [Rule-based results](../evaluation/reports/latest_rule-based.md) cover 40 cases across 13 distinct prompts. [Gemini](../evaluation/reports/latest_gemini.md) has no recorded run. |

## Experience and delivery

| ID | Delivered behavior | Evidence or boundary |
| --- | --- | --- |
| G1 | Tool calls and results stream to chat | [Chat API](../backend/app/api/chat.py) and [client hook](../frontend/hooks/useChat.ts). The final text arrives in one event. |
| G2 | Repeat a previous order using account history | [History tests](../backend/tests/test_memory_and_live.py) use non-cancelled orders. A new account has no usual order. |
| G3 | Live order changes | [Event stream](../backend/app/services/events.py) and [client reconnect](../frontend/hooks/useOrderEvents.ts). Missed events have no durable replay. |
| UI | Browse, chat restoration, cart and profile forms | Production build passed. Hosted routes responded. [Manual browser checks](TESTING_GUIDE.md#manual-walkthrough) remain important for the latest UI. |
| Hosting | Next.js and FastAPI share a Render service with Neon storage | [Deployment guide](DEPLOYMENT.md) and [live docs](https://twiggy-genie-api-p2kt.onrender.com/docs). A separate Vercel host is optional. |
| Language | Selected Hinglish quantities and budget phrases | [Planner](../backend/app/agents/rule_based.py). General multilingual understanding remains unmeasured. |
| Beyond current scope | Voice, group carts, split payments and learned recommendations | No implementation claimed. |

## How to review a change

- **Local correctness** · Run [the suite](TESTING_GUIDE.md#local-backend-suite) and record skips.
- **Hosted behavior** · Follow [release acceptance](DEPLOYMENT.md#release-acceptance) with a synthetic profile.
- **Planner performance** · Compare provider-specific results and inspect the missed cases. A passing unit test does not establish model quality.

[Engineering audit](FINAL_AUDIT.md) · [Original planning assumptions](PHASE1_ANALYSIS_AND_PLAN.md)
