> Historical document from the original ZIP. For this release use [deployment](DEPLOYMENT.md) and [audit](FINAL_AUDIT.md). Previous counts and setup assumptions may be obsolete.

# Requirement matrix (updated only for items that passed a test)

Legend: ✅ passed a test in this repo · 🟡 implemented, not verified live · ❌ not done

| ID | Requirement | Implementation | Test | Status |
|---|---|---|---|---|
| Data | Idempotent import 120/3000, malformed handling | `services/importer.py`, `scripts/import_dataset.py` | `test_foundation` (counts, idempotent, malformed) + run on real Postgres | ✅ |
| Data | Dataset out of git + reproducible fetch | `.gitignore`, `scripts/download_dataset.py`, `backend/scripts/ensure_dataset.py` | download script run against the local zip; **CloudFront URL not fetched from this sandbox** | 🟡 |
| M1 | Register/login/hash/tokens/profile/isolation | `services/users.py`, `security/*`, `api/routes.py` | `test_foundation`, `test_orders` isolation | ✅ |
| M1 | `POST /api/eval/token` exact contract | `api/routes.eval_token` | `test_eval_token_*` | ✅ |
| M1 | Eval token works on MCP | same token store | `test_mcp` (all MCP tests use eval tokens) | ✅ |
| M2 | Search filters (cuisine, veg, price, rating, ETA, city, availability) | `services/catalog.py` | `test_search_filters`, `test_eta_is_not_constant` | ✅ |
| M2 | Menu, cart add/remove/qty/view, totals, fee | `services/cart.py` | `test_cart_total_math`, `test_one_restaurant_per_cart` | ✅ |
| M2 | ETA = prep + distance model (documented) | `services/eta.py` | `test_eta_is_not_constant` | ✅ |
| M2 | Lifecycle, simulator, invalid transitions, history, cancel | `services/lifecycle.py` | `test_simulator_walks_*`, `test_invalid_transitions_*`, `test_cancel_*` | ✅ |
| M2 | Closed restaurants refuse orders | `guardrails.assert_restaurant_open` | `test_closed_*` (REST + MCP) | ✅ |
| M3 | 8 tools, exact names, typed in/out schemas, auth, `/mcp`, Streamable HTTP | `mcp/server.py` | `test_lists_exactly_eight_tools_with_typed_schemas`, flow, 401, validation | ✅ (official client over real HTTP) |
| M3 | Tested with MCP Inspector | n/a | Official Inspector **CLI** (`@modelcontextprotocol/inspector --cli`) listed the 8 tools and called `add_to_cart` over Streamable HTTP with a bearer header against a local server. Inspector browser UI and a *remote* URL not tried | ✅ local CLI / 🟡 remote |
| M3-crit | place_order needs valid, unexpired, single-use, user-bound, cart-matching confirmation | `services/orders.py`, `models.Confirmation` | invalid, expired, reused, other user, cart change ×3, hash tamper, superseded, profile change; Postgres race | ✅ |
| M4 | Agent over the same MCP tools | `agents/runtime.py`, `agents/mcp_client.py` | `test_agent.py` (real MCP over HTTP) | ✅ (runtime) |
| M4 | NL understanding, multi-turn edits, clarification, confirmation, traces, error handling | runtime + providers | `test_agent.py` | ✅ with rule-based planner; 🟡 with Gemini (never run) |
| M5 | Allergen / diet / budget / >₹2000 / injection / auth / integrity guardrails with negative tests | `services/guardrails.py` + above | `test_guardrails.py`, `test_orders.py`, `test_agent.py` | ✅ |
| M6 | Eval runner, ≥25 intents (all 40), metrics, report | `evaluation/` | run: **38/40, 0 violations** (rule-based). Gemini **NOT RUN** | ✅ framework / ❌ LLM numbers |
| G1 | SSE streaming + tool traces | `api/chat.py`, `hooks/useChat.ts` | `test_chat_endpoint_streams_sse`, UI run | ✅ (event-level; final text not token-streamed) |
| G2 | Preference memory from real history | `chat.profile_dict`, runtime context | `test_my_usual_*` | ✅ rule-based / 🟡 Gemini |
| G3 | Live order-status push | `services/events.py`, `/api/events`, simulator | `test_order_status_is_pushed_over_sse` | ✅ |
| Bonus | Hinglish, voice, group order, contextual recs | | | ❌ |
| UI | 10 screens, responsive | `frontend/` | `tsc`, `next build`, Playwright run: signup→chat→preview→confirm→tracking (DELIVERED) + mobile screenshot | ✅ local only |
| Deploy | Neon + Render + Vercel live, verified | `render.yaml`, `vercel.json`, `start.sh`, Dockerfile | **none: no accounts/URLs** | ❌ |
| Docs | README, ARCHITECTURE | this repo | n/a | ✅ |

## Post-deploy smoke checklist (to run once URLs exist)
incognito load · signup/login · `POST /api/eval/token` → use token on `/mcp` with MCP Inspector · search → add → preview → place → track · cross-user access denied ·
allergen/diet/closed rejection via MCP · expired/invalid confirmation · chat with Gemini key set · run `evaluation/runner.py --provider gemini --base-url <url>`.
