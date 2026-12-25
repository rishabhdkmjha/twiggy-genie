# Twiggy Genie: Architecture (as implemented)

## 1. Components
```
 Browser: Genie web (Next.js)            External MCP clients (Claude Desktop, Cursor, Inspector)
   │ REST + SSE (user bearer token)          │ Streamable HTTP  POST /mcp  (bearer token)
   ▼                                         ▼
 ┌──────────────────────── FastAPI app (one process, Render) ────────────────────────┐
 │ api/routes.py  api/chat.py     mcp/server.py (8 tools, bearer middleware)          │
 │      │  ▲                              │                                           │
 │      │  └── agents/runtime.py ──MCP over HTTP (loopback, user's token)──► /mcp      │
 │      ▼                                  ▼                                           │
 │  services/: catalog · cart · orders · lifecycle · guardrails · allergens · eta     │
 └──────────────────────────────────────┬──────────────────────────────────────────────┘
                                        ▼  SQLAlchemy 2 + Alembic
                                  PostgreSQL (Neon)  (SQLite in tests)
```
* **Commerce API** (`api/routes.py` → `services/`): auth, profile, search, menus, cart, preview/place, orders.
* **MCP server** (`mcp/server.py`): the eight tools are thin wrappers over the *same* services. Stateless Streamable HTTP
  (`stateless_http=True`, JSON responses), mounted last at `/` so `/mcp` resolves exactly. ASGI middleware returns 401 for
  missing/invalid bearer tokens; each tool also resolves the user from the request headers (defence in depth).
* **Genie web** (`frontend/`): only calls the REST API; it has no way to alter carts/orders except through validated endpoints.
* **Agent** (`agents/`): provider-independent runtime; it acts *only* through the MCP server using the caller's own token.

## 2. Request flows
*Chat:* `POST /api/chat` → load/create `Conversation` (owner-checked) → `GenieAgent.run_turn` streams SSE events
(`tool_call`, `tool_result`, `gate`, `text`, `done`) → state saved in `conversations`.
*MCP:* client → `/mcp` (bearer) → tool → `_run()` opens a DB session in a worker thread, authenticates, calls the service, maps `DomainError` → `isError` result with JSON `{code,message,details}`.

## 3. Agent workflow
`run_turn`:
1. **Confirmation gate (code, before any LLM):** if the message is an explicit confirmation (`policy.is_explicit_confirmation`: bare affirmations only; questions, negations or added content don't count) and a pending preview exists → the runtime itself calls `place_order` with the confirmation_id *it stored from the last `preview_order` result*. Above ₹2000 it first asks again; only a second confirmation places the order. A confirmation with no pending preview triggers a fresh preview instead of an order.
2. Any non-confirmation message **voids** the pending preview, so a later "yes" can only relate to the latest preview.
3. **Clarification gate:** vague or reference-without-context requests ("something nice", "make it two" with an empty cart) get one question and no tool calls.
4. **Tool loop** (≤8 steps): provider proposes tool calls; `place_order` is not even listed to the model and is blocked if attempted; `cancel_order` is also hidden and runtime-only, with an explicit command scoped to the last order in this chat. Tool results are compacted into valid JSON for the model; traces are redacted.
5. **Output checks:** a reply claiming an order was placed without a successful `place_order` is rewritten; the order preview is rendered by code (not by the model) and appended after `preview_order`.

Providers (`agents/types.LLMProvider`): `GeminiProvider` (real LLM; **not exercised live**), `RuleBasedProvider` (deterministic regex planner, labelled "not an LLM" in reports). Adding another provider means implementing `generate()`.

### Runtime boundaries

The app releases DB sessions before long streams. A completed turn saves state before sending done. The UI reads has_pending_preview and reconnects live status with backoff. A disconnect may lose events. Order history is the recovery path. Concurrent tabs may still overwrite conversation state.

The provider receives compact results without restaurant descriptions, confirmation IDs or the address field. Rendered messages may still contain addresses. Use demo data. Gemini function calls retain opaque SDK signatures and adjacent responses are grouped. A valid preview ends the normal planning loop without another generation. Common unsaved restrictions prompt a profile update. The profile is authoritative. Language parsing is incomplete.

PostgreSQL serializes cart, profile, preview and checkout operations with a user row lock before confirmation locks. The order table still enforces uniqueness. SQLite is for local development. The simulator skips busy order rows. Search batch-loads dishes and reuses the delivery point. Readiness requires at least 120 restaurants and 3,000 dishes. Liveness does no DB work.

## 4. Database (see `app/models/__init__.py`, migrations 0001–0002)
`users` (diet, allergens[canonical], other_allergens[unverifiable], city, address, budget, is_eval) · `auth_tokens` (SHA-256 hash only, expiry, revoked) · `restaurants` · `dishes` (FK restaurant; veg_type, jain_friendly, spice, allergens JSON, `allergens_known`, price, prep, rating) · `carts` (1 per user, single restaurant) / `cart_items` (unique cart+dish) · `confirmations` · `orders` (**unique `confirmation_id`**) / `order_items` (snapshots) / `order_events` (append-only history) · `conversations`.

## 5. Authentication
Argon2id password hashes. Opaque `tg_…` bearer tokens (256-bit random), only digests stored, expiring (30 d; 7 d for eval tokens), revocable via logout. Same token authenticates REST, SSE and MCP. `POST /api/eval/token` creates a fresh user per call from `{profile:{diet,allergens,city,budget}}` and returns `{token}`; allergen synonyms are normalised (`peanuts`→`peanut`); unrecognised allergens are stored as *unverifiable* (never dropped).
Isolation: every query is scoped by `user_id`; other users' orders/confirmations/conversations return the same "not found"/"invalid" error as nonexistent ones (no existence leak).

## 6. Confirmation ID design
`preview_order` → validates everything, voids earlier open confirmations, stores a `confirmations` row: random `cf_…` id (server-side `secrets`), `user_id`, SHA-256 **cart hash** over (restaurant, sorted (dish, qty, price), subtotal, fee, total), totals, `expires_at` (10 min), `used_at`, `invalidated_at`, high-value flag, explicit budget.
`place_order(confirmation_id, confirm_high_value)` in one transaction: `SELECT … FOR UPDATE` the row → reject if missing **or owned by another user** (`INVALID_CONFIRMATION`), used, invalidated (any cart/profile change voids it), expired, or high-value without ack → re-run **all** guardrails on the current cart → recompute the hash and compare (`CART_CHANGED`) → atomic claim `UPDATE … SET used_at WHERE used_at IS NULL` (rowcount must be 1) → create order → clear cart. `orders.confirmation_id` is unique, so even a logic bug cannot create two orders. Verified on real PostgreSQL: 8 parallel `place_order` calls → exactly one order.

## 7. Guardrail architecture (all in `services/`, shared by REST/MCP/agent)
| Rule | Where | Behaviour |
|---|---|---|
| Diet | `guardrails.diet_allows` | from dataset `veg_type`/`jain_friendly` only; veg=veg, eggetarian=veg+egg, jain=veg∧jain_friendly, unknown classification → blocked |
| Allergens | `guardrails.dish_violations` | set intersection with dish allergens; dish with missing/unrecognised allergen data → blocked for users with allergens; user allergens outside the 7-token vocabulary → everything blocked (cannot verify) |
| Budget | `assert_within_budget` | total incl. delivery ≤ explicit request budget, else profile budget; checked at add, preview and place |
| >₹2000 | `requires_high_value_ack` + `place_order` | needs `confirm_high_value=true` stored against the confirmation |
| Closed | `assert_restaurant_open` | add, preview, place (re-checked) |
| Ownership | queries scoped by user | cart, orders, confirmations, conversations |
| Integrity | confirmation row + unique FK | single use |
| Injection | `sanitize_untrusted_text` + no tool takes address/trigger from text | instruction-like sentences stripped from restaurant descriptions (flagged); delivery address only from profile; model prompt marks tool output as data |

Search additionally hides unsafe dishes and reports `excluded_by_safety_count` / examples so the agent can explain a refusal.

## 8. Order lifecycle
`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`, `CANCELLED` from PLACED/ACCEPTED only; transition table in `lifecycle.TRANSITIONS`, guarded by `transition()`; history in `order_events`. The simulator is a pure function of `created_at` and `now` (accepted +30 s, preparing +90 s, out-for-delivery after prep minutes, delivered after travel minutes, all divided by `SIM_SPEED`). It runs lazily on every read (so it works while a free host sleeps) and while SSE listeners are connected in a background task that publishes each transition to the in-process event bus → `GET /api/events` SSE.
**ETA** = max prep time of items + `ceil(1.3 × haversine_km / 20 km/h × 60) + 5 min`; user location = profile lat/lng or the centroid of the city's restaurants; if the restaurant is in a different city than the profile, the delivery point is the restaurant city's centroid (and the cart warns). Delivery fee: ₹0 if subtotal ≥ ₹400 else `min(60, round(15 + 3·km))`.

## 9. Deployment architecture (prepared, not performed)
Vercel (frontend) → Render free web service (API + MCP, one process) → Neon (Postgres). `scripts/start.sh` runs migrations, imports the dataset if empty, then serves. See docs/DEPLOYMENT.md for monitoring and cost limits.

## 10. Trade-offs
* **Single process** for API + MCP + agent loopback: simplest on one free instance; the agent calls `/mcp` over loopback HTTP so it genuinely uses the same protocol surface as external clients (cost: a few ms and one extra connection per turn).
* **Custom agent loop instead of LangGraph:** the brief allows an equally reliable tool-calling architecture; the loop is ~150 lines, and the safety gates are easier to explain and test than graph edges.
* **Opaque tokens over JWT:** revocable, nothing to leak from the DB, no key management.
* **Fail-closed on unverifiable allergens** may block users with exotic allergens entirely; safer than guessing.
* **MCP SDK 1.x pinned** (2.x renamed FastMCP and changed APIs).
* **Lazy simulator + background tick**: correctness doesn't depend on the process staying awake.
* **Rule-based planner** gives a reproducible, key-free way to exercise the entire stack, at the cost of not being evidence about LLM quality.
