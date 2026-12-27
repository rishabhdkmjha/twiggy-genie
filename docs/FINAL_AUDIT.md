# Twiggy Genie · Engineering audit

[Twiggy Genie](../README.md) · [Quick start](../QUICK_START.md) · [Architecture](../ARCHITECTURE.md) · [Testing](../docs/TESTING_GUIDE.md) · [Live demo](https://twiggy-genie-api-p2kt.onrender.com/)

**Review scope** · The deployed rule-based demo, release `02b7f26`, the recorded local checks and the supplied evaluation artifacts. This review describes functional evidence. It does not certify production readiness, billing limits or general model accuracy.

## Release at a glance

| Area | Evidence | Boundary |
| --- | --- | --- |
| Hosted application | [Website](https://twiggy-genie-api-p2kt.onrender.com/) and [API docs](https://twiggy-genie-api-p2kt.onrender.com/docs) share Render. Health and readiness responded successfully. | Readiness checks the database and catalog counts. It cannot establish chat quality. |
| Checkout | A live demo profile reached a preview, switched restaurants and invalidated the prior preview. | The hosted check deliberately stopped before placement. |
| Backend | Release `02b7f26` passed 87 tests, with the PostgreSQL concurrency case skipped. | Earlier [captured output](TEST_RESULTS.txt) includes a separate local PostgreSQL run. |
| Frontend | The production build passed. Seven hosted pages returned HTTP 200. | An HTTP check does not exercise buttons, mobile layout or the entire signup flow. |
| Agent | [Rule-based benchmark](../evaluation/reports/latest_rule-based.md) recorded 35 successes in 40 cases. | The benchmark predates the latest search changes. There is [no Gemini score](../evaluation/reports/latest_gemini.md). |

## What changed after the original audit

### Startup and hosting

The initial hosted release downloaded the catalog but failed its port check while importing data. [Commit 7788710](https://github.com/rishabhdkmjha/twiggy-genie/commit/7788710) replaced per-row lookups with batch reads. The same release served the web app and API from one Render service. The [startup script](../backend/scripts/start.sh) still requires a successful migration and import before opening the public port.

### Dish matching and user control

A Delhi vegetarian search for biryani returned an unrelated warning about a chicken roll because a restaurant name matched. [Commit 02b7f26](https://github.com/rishabhdkmjha/twiggy-genie/commit/02b7f26) added dish-only matching to chat searches. The hosted retest reported no eligible biryani and listed relevant paneer options on the next search. Neither search modified the cart.

The same release added same-tab transcript restoration, explicit cart replacement, loading and retry states, city selection and decimal rating support. The [agent regression tests](../backend/tests/test_agent.py) verify transcript ownership and stale-preview handling.

## Checkout evidence

The server records the user, cart fingerprint, totals, budget, expiry and acknowledgment requirement for each preview. Changing a profile or cart invalidates earlier previews. The order transaction checks the current cart again before writing an order.

An earlier local PostgreSQL test sent eight simultaneous requests for one confirmation. One succeeded and seven returned `CONFIRMATION_USED`. That result covers one contention scenario. Repeat the [database test](TESTING_GUIDE.md#postgresql-concurrency) after transaction or schema changes.

For orders above ₹2,000, chat requires a second explicit reply. External REST and MCP clients supply an acknowledgment flag and remain responsible for collecting genuine consent.

## How to read the benchmark

The [25 December 2026 report](../evaluation/reports/latest_rule-based.md) contains 40 cases across 13 distinct phrasings, 1.85 average tool calls and 873.1 ms mean latency. These numbers belong to that specific local run. The [earlier audit](https://github.com/rishabhdkmjha/twiggy-genie/blob/49ff5c76a07fd6296f127c35439a7928fde02d42/docs/FINAL_AUDIT.md) recorded different timing on another run.

| Cases | What the scorer could not verify |
| --- | --- |
| 5 | A high-value paneer biryani preview in Pune. The requested item was unavailable and the profile also had a ₹400 budget. |
| 15 and 29 | Chicken biryani previews in Delhi and Pune. The open menus lacked the requested dish. |
| 20 and 34 | A priced dessert within ₹150 including delivery for vegetarian profiles avoiding tree nuts in Mumbai and Hyderabad. |

All five remain misses. The evaluation checks structured outcomes and selected constraints. It cannot determine whether every conversational response was helpful. The planner was developed with these examples in view.

## Remaining work

| Priority | Risk | Useful next check |
| --- | --- | --- |
| 1 | Public endpoints lack request quotas. Demo transcripts may include addresses. | Review usage limits, token handling, retention and logging before broader access. Use fictional data. |
| 2 | Live model behavior remains unmeasured. | Run one [Gemini check](TESTING_GUIDE.md#optional-gemini-checks), then evaluate unfamiliar requests and cost separately. |
| 3 | Multiple tabs can overwrite a conversation. Reconnected streams can miss events. | Exercise concurrent edits and interrupted responses. Verify recovery through Orders and Cart. |
| 4 | The browser test uses the old city field. | Update its selectors and rerun the [desktop and mobile walkthrough](TESTING_GUIDE.md#manual-walkthrough). |
| 5 | Limited language parsing and menu metadata constrain recommendations. | Add unavailable dishes, compound restrictions, mixed languages and ambiguous edits to a held-out set. |

[Requirements matrix](REQUIREMENTS_MATRIX.md) · [Prior audit and original change list](https://github.com/rishabhdkmjha/twiggy-genie/blob/49ff5c76a07fd6296f127c35439a7928fde02d42/docs/FINAL_AUDIT.md) · [Maintainer handover](../PROJECT_HANDOVER.md)
