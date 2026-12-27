# Twiggy Genie · Design decisions from Phase 1

[Twiggy Genie](../README.md) · [Quick start](../QUICK_START.md) · [Architecture](../ARCHITECTURE.md) · [Testing](../docs/TESTING_GUIDE.md) · [Live demo](https://twiggy-genie-api-p2kt.onrender.com/)

**Planning snapshot · 21 December 2026**

The original brief asked for a conversational ordering experience, typed MCP tools and measurable results. This retrospective connects the initial dataset findings to the choices that shipped. The [original planning document](https://github.com/rishabhdkmjha/twiggy-genie/blob/49ff5c76a07fd6296f127c35439a7928fde02d42/docs/PHASE1_ANALYSIS_AND_PLAN.md) preserves the initial estimates, provider research and open questions.

## What the dataset told us

| Observation from the organizer's v1 dataset | Design consequence |
| --- | --- |
| Six cities, 20 restaurants per city, 25 dishes per restaurant | Use a city selector and check minimum catalog counts at startup. |
| 2,032 vegetarian, 193 egg and 775 non-vegetarian dishes | Filter on structured classification rather than a dish's name. |
| 768 vegetarian dishes marked Jain-friendly | Require both the vegetarian classification and the Jain flag. |
| Seven allergen categories and no complete ingredient list | Normalize aliases, preserve unknown restrictions and decline orders that cannot be checked. |
| Prices from ₹92 to ₹706, prep times from 10 to 30 minutes and spice levels from 0 to 5 | Keep price per dish, delivered total, preparation time and travel time separate. |
| Nine restaurants marked closed and some opening hours spanning midnight | Treat `is_open` as authoritative and display the listed hours as context. |
| Repeated dish names and variants across restaurants | Use dish IDs for cart operations and display the restaurant with a search result. |
| Eight descriptions contained instruction-like text | Treat catalog text as untrusted data. Exclude descriptions from the planner's compact tool results. |

The supported allergen vocabulary is `dairy`, `gluten`, `soy`, `peanut`, `tree_nut`, `egg` and `shellfish`. See [normalization rules](../backend/app/services/allergens.py) and the [guardrail tests](../backend/tests/test_guardrails.py).

## Requests that shaped the design

| Example | What makes it difficult | Expected response |
| --- | --- | --- |
| “Make it two” | An empty cart has no item to edit. | Ask which dish the customer means. |
| “My usual” | A new account has no past order. | Explain that history is empty and ask for a dish. |
| “Chinese food, I am allergic to soy” | A cuisine preference can conflict with saved restrictions. | Enforce the saved profile and avoid an incompatible substitute. |
| “Order 10 paneer biryanis for the office” | A matching menu, budget and second confirmation may all matter. | Verify availability and delivered cost before asking for consent. |
| “Show me veg biryani under 300” | A restaurant can contain “Biryani” in its name without offering the requested dish. | Match dishes directly. Keep the cart unchanged while browsing. |

## How the plan evolved

| Initial question | Decision in the deployed project |
| --- | --- |
| How should a browser and an external client share a cart? | REST and MCP resolve the same bearer identity and call shared commerce services. |
| Who should authorize checkout? | The chat runtime handles explicit confirmations. The database binds each preview to a user, a cart and an expiry. |
| How can the app run without a paid model? | A deterministic planner exercises the same tools and server checks. Gemini remains optional. |
| Where should the frontend run? | The deployed service serves Next.js and FastAPI together on Render. Neon stores application data. |
| What should evaluation measure? | Check API outcomes, constraints, calls and timing. The recorded sample has **40 cases across 13 distinct prompts**. |

## What to investigate next

1. Compare new paraphrases and unavailable-item requests against the [recorded baseline](../evaluation/reports/latest_rule-based.md).
2. Measure Gemini tool use, cost and response time independently before claiming provider performance.
3. Verify how interrupted streams, multiple tabs and slow connections affect checkout recovery.
4. Revisit infrastructure limits using current provider settings before scaling. The original free-tier research is historical.

[Current architecture](../ARCHITECTURE.md) · [Requirement evidence](REQUIREMENTS_MATRIX.md) · [Engineering audit](FINAL_AUDIT.md)
