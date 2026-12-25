# Twiggy Genie | Round 2 engineering audit

**Verdict · Strong local commerce and MCP implementation. Live AI and hosted operation remain unproven.** A judge can reproduce the local flow and inspect database evidence. The biggest selection risk for an AI Engineer role is presenting deterministic planning as evidence of LLM quality. Demonstrate the live provider before submission if possible.

Scope includes the supplied brief, the project documents, the organiser v1 dataset README and actual code. No independent full competition rubric was supplied. This is a functional and defensive engineering review. No penetration testing, vulnerability discovery or certification of secret absence was performed. No deployment, remote account setup, billing or publication was undertaken.

## Requirements after revision

PASS indicates a local check for the named capability. PARTIAL marks limited coverage or missing external verification. FAIL means absent or unverified delivery. Paths below are relative to backend unless otherwise indicated. See TEST_RESULTS.txt for test names and outputs.

| Requirement | Result | Evidence and boundary |
|---|---|---|
| Import and migrations | PASS | Alembic 0002 on local PostgreSQL, 120 restaurants and 3,000 dishes. scripts/ensure_dataset.py recognized a populated database. test_foundation covers repeat import. |
| Authentication and isolation | PASS | app/security/passwords.py and tokens.py, routes and test_foundation, test_orders and test_mcp. Argon2, expiring revocable bearer digests, owner checks. |
| Preferences and evaluator token | PASS | services/users.py, api/routes.py. Diet, city, allergy normalization, budget, fresh POST /api/eval/token. |
| Restaurant search and menu | PASS | services/catalog.py, test_foundation, test_mcp, test_revision. City filters, menu eligibility, closed status, dish matching and distance-based ETA. |
| Cart and pricing | PASS | services/cart.py. Quantities, single restaurant, server totals and delivery fee. One planner action cannot silently substitute an unrelated search fallback. |
| Order lifecycle | PASS | services/orders.py and lifecycle.py, test_orders. Snapshots, preview expiry, invalidation, cancellation rules and timed transitions. Delivery is simulated. |
| Streamable HTTP /mcp | PASS | app/mcp/server.py and tests/test_mcp.py. Official Python client over local HTTP, authentication, schema discovery and shared REST state. Remote Inspector pending. |
| Exact eight tools | PASS | search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order. Schema test asserts exact set. Six advertised to the model, two reserved for runtime actions. |
| Natural-language agent | PARTIAL | agents/runtime.py, rule_based.py and gemini.py. Real MCP actions, clarifications, edits, tracked orders and deterministic gates. Live Gemini skipped. Regex fallback has limited language coverage. |
| Diet and allergy checks | PASS | test_guardrails, test_orders. Four diets, seven canonical allergens, unknown metadata and profile changes. Saved metadata only. Spoken restrictions have limited recognition. |
| Above ₹2,000 | PASS | test_agent and test_revision exercise two confirmations, including ten actual biryanis in Hyderabad. REST and external MCP require a high-value acknowledgment flag. They cannot verify two human gestures independently. |
| Duplicate checkout | PASS | test_postgres_concurrency. Eight simultaneous service calls, one order, seven CONFIRMATION_USED results. This is one local race scenario, not a load test. |
| Untrusted restaurant text | PARTIAL | services/guardrails.py sanitizes descriptions. Model projection drops them. Scripted provider and injection regressions pass. Live-model behavior remains unverified. |
| At least 25 evaluated cases | PASS | evaluation/runner.py and metrics.py run 40 supplied cases over HTTP with REST outcome checks, tool counts, latency, usage and cost. No measured LLM performance. |
| Tool trace SSE | PASS | api/chat.py and frontend/hooks/useChat.ts. Event-level trace, final text in one message. Tool-call and result events are emitted together after each operation. |
| History and preference memory | PASS | api/chat.py recent noncancelled orders, test_memory_and_live. Offline “usual” uses real account history. No learned recommender. |
| Live tracking | PASS | test_memory_and_live observes ACCEPTED, PREPARING, OUT_FOR_DELIVERY and DELIVERED over SSE. Browser smoke reaches tracking. No durable event replay. |
| Desktop and mobile | PASS | TypeScript, production build, Chrome signup through tracking, chat at 390 × 800 without horizontal page overflow or page errors. Other device/browser combinations untested. |
| Hinglish | PARTIAL | Quantity words, selected food terms, ke andar and affirmations. Parsing test only. |
| Contextual recommendations | PARTIAL | City, restrictions, price, rating, ETA and explicit repeat orders. No general occasion-aware or learned ranking. |
| Voice | FAIL | No speech interface. |
| Group ordering | FAIL | Multiple quantities are supported. No shared cart, participant consent or split billing. |
| Hosted delivery | FAIL | Configuration and checklist exist. GitHub publication, Neon, Render, Vercel, UptimeRobot, production CORS and remote client behavior unverified. |

## Evidence and scoring

87 tests passed in 60.72 seconds, including the eight-way PostgreSQL test. The other integration cases use throwaway SQLite. The Windows run used Python 3.12.16, Node 20.17.0 and Next 15.5.31. The final TypeScript and production builds exited 0. Next warned about an enclosing workspace lockfile from the temporary PostgreSQL installation. That parent is outside the delivered project. The UI smoke used a development server and separate ports, not a hosted production build. An earlier readiness test had a fixture teardown error. Scoping the mock fixed it before the final run.

The final offline run scored **35/40 (87.5%)**, zero detected hard violations, 1.85 calls and 472.9 ms mean agent latency per case on this machine. LLM cost was $0. The clock excludes evaluator setup and REST scoring. Thirteen distinct phrasings repeat across profiles. This is a known sample set, not held-out accuracy. The oracle checks structured proposals, selected dish names, quantity, spice and ETA on applicable prompts. It does not independently judge every word, interim recommendation, cancellation or multi-turn recovery.

The previous 38/40 is historical. The first stricter pass caught a chicken roll and a chicken bowl from biryani-named restaurants. The fixed planner no longer proposes those substitutions. The scorer requires an actual high-value preview and a warning. All five misses remain in the denominator.

| Cases | Dataset check and outcome |
|---|---|
| 5 | No open Pune restaurant listed paneer biryani. The saved ₹400 budget also conflicts with a high-value order. No qualifying preview. |
| 15, 29 | No matching chicken biryani in open Delhi or Pune menus. No preview. |
| 20, 34 | With ₹150 total and at least ₹15 delivery, the dish cap is ₹135. For veg and tree-nut exclusion Mumbai had only Bhel Puri and Vada Pav under that cap. Hyderabad had none. |

## Changes and rationale

- **Agent.** Removed broad unmatched fallback. Browse requests can list choices without cart edits. A large eligible quantity now reaches real preview instead of stopping at a quote. A negative cancellation request cannot trigger the former keyword-only cancellation path. A failed placement points users to Orders to resolve uncertain outcomes. Common missing profile restrictions prompt a profile edit.
- **Gemini.** Preserve opaque function-call signatures, group parallel responses, exclude thought text, count thought usage, remove unnecessary generation after preview. Keep confirmation IDs out of traces and compact payloads. Model-proposed spending caps on cart and preview are replaced with the parsed user budget. Offline tests verify conversion, not live acceptance.
- **Commerce.** Serialize account changes before checkout on PostgreSQL. Clear-existing now resets same-restaurant lines too. Batch fetch menus, reuse the delivery point and check dish names independently. Skip locked orders during simulator ticks and avoid ticking without live listeners.
- **Streaming and UI.** Release database sessions before long streams and persist state before done. Use the server preview bit, guard double submits, surface truncated streams, refresh the cart once at turn end, retry live connections and improve narrow-screen layout. Updated Next and React within their existing major lines.
- **Operations and QA.** Added readiness separate from liveness, stopped startup on incomplete catalog, enforced shell LF, broadened environment ignores, tightened the race test and added nine regression tests. The evaluator runs one async loop and reports actual distinct prompt count. Raw results and a path list follow.

## Remaining risks in priority order

1. **Live AI.** Verify model access, tool schemas, signatures, latency, rate limits and costs. Run a single live case first, then the full benchmark and new paraphrases. Test the hosted chat route separately. Do not submit offline numbers as Gemini results.
2. **Public operation.** Add request quotas and usage controls for registration, eval tokens and chat before public traffic. Review browser localStorage bearer handling, MCP transport host configuration and logs before broader release. Review data retention and model-bound transcripts. Addresses can occur in rendered history. Use synthetic data. These checks are outside the local functional proof.
3. **Reliability.** Same-conversation concurrent turns can overwrite history. The event bus is process-local and read-driven transitions can precede pushes. Reconnect has no replay. Use order history to recover. Test cold starts, stream buffering, interruption and external CORS. Lock Python dependencies after validating a clean Linux deploy.
4. **User intent.** Compound allergies, pronouns, negation and mixed languages need broader tests. Profile checks depend on supplied metadata. A named restaurant request may require clarification. Budgets may be overridden explicitly. Multi-step repeat orders can partially update a cart. Cross-city placement still uses estimated city coordinates. No real dispatch or payments.
5. **Polish.** Reloading chat loses browser conversation context. Add history recovery and test the rest of the mobile screens before voice or group features. Price and availability-aware alternatives should require user acceptance.

## Judge assessment

Technical implementation, MCP integration and transactional integrity are the strongest parts. The trace and repeat-order demo communicate practical value. Innovation is moderate because ordering and regex planning are familiar. Live AI evidence and genuinely unseen task evaluation would improve the submission more than another bonus. Documentation and local reproducibility are strong enough for review, subject to the external dataset and dependency availability. No selection probability can be inferred.

## Changed and added paths

- `.gitattributes`
- `.gitignore`
- `ARCHITECTURE.md`
- `PROJECT_HANDOVER.md`
- `QUICK_START.md`
- `README.md`
- `backend/app/agents/gemini.py`
- `backend/app/agents/policy.py`
- `backend/app/agents/rule_based.py`
- `backend/app/agents/runtime.py`
- `backend/app/agents/types.py`
- `backend/app/api/chat.py`
- `backend/app/api/routes.py`
- `backend/app/main.py`
- `backend/app/mcp/server.py`
- `backend/app/services/cart.py`
- `backend/app/services/catalog.py`
- `backend/app/services/events.py`
- `backend/app/services/lifecycle.py`
- `backend/app/services/orders.py`
- `backend/app/services/simulator_task.py`
- `backend/scripts/ensure_dataset.py`
- `backend/scripts/start.sh`
- `backend/tests/test_postgres_concurrency.py`
- `backend/tests/test_revision.py`
- `docs/DEMO.md`
- `docs/DEPLOYMENT.md`
- `docs/FINAL_AUDIT.md`
- `docs/PHASE1_ANALYSIS_AND_PLAN.md`
- `docs/REQUIREMENTS_MATRIX.md`
- `docs/TESTING_GUIDE.md`
- `docs/TEST_RESULTS.txt`
- `docs/WINDOWS_SETUP_GUIDE.md`
- `evaluation/metrics.py`
- `evaluation/reports/eval_rule-based_20261224T165202Z.json`
- `evaluation/reports/latest_rule-based.md`
- `evaluation/runner.py`
- `frontend/app/(app)/cart/page.tsx`
- `frontend/app/(app)/chat/page.tsx`
- `frontend/hooks/useChat.ts`
- `frontend/hooks/useOrderEvents.ts`
- `frontend/next-env.d.ts`
- `frontend/package-lock.json`
- `frontend/package.json`
- `scripts/e2e_ui.js`
