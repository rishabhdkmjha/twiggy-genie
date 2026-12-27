# Twiggy Genie · Four-minute demo

[Twiggy Genie](../README.md) · [Quick start](../QUICK_START.md) · [Architecture](../ARCHITECTURE.md) · [Testing](../docs/TESTING_GUIDE.md) · [Live demo](https://twiggy-genie-api-p2kt.onrender.com/)

**The story** · A customer asks for ideas, changes their mind and stays in control of checkout. Show the cart and the conversation together so viewers can see exactly when the app changes state.

## Before you start

Open [the website](https://twiggy-genie-api-p2kt.onrender.com/), [readiness](https://twiggy-genie-api-p2kt.onrender.com/ready) and the [recorded evaluation](../evaluation/reports/latest_rule-based.md). Give the free service time to wake up. Use a fresh fictional profile in **Delhi**, choose **veg** and leave the budget blank. Keep tokens, API keys and real addresses off screen.

The demo uses a rule-based planner. Orders and delivery are simulated. The optional Gemini integration has no recorded live benchmark.

## Run the demo

| Time | On screen | What to explain |
| --- | --- | --- |
| 0:00–0:35 | Ask `Show me paneer`. Point to dish names, restaurant names and prices. | A search can compare choices without filling the cart. |
| 0:35–1:10 | Ask `Order a paneer dish` and expand the tool trace. | Genie uses the same authenticated MCP tools as external clients. The server calculates the delivery fee and total. |
| 1:10–1:45 | Say `Make it two`. Check the quantity and new total. | Only the latest valid preview can be used. The delivery fee can change when the subtotal changes. |
| 1:45–2:20 | Visit **Browse**, then return to **Genie** in the same tab. | The browser restores the saved conversation. The server checks whether the preview is still valid. |
| 2:20–3:00 | Review the amount before choosing **Confirm order**. Open **Orders**. | Show the order ID and timeline. Cancellation is available during the first two states. |
| 3:00–3:30 | Open [Swagger UI](https://twiggy-genie-api-p2kt.onrender.com/docs) and the [checkout sequence](../ARCHITECTURE.md#who-can-place-an-order). | REST and MCP share one set of checkout rules. The planner cannot invoke placement directly. |
| 3:30–4:00 | Show one miss in the evaluation report. | The rule-based planner completed 35 of 40 sample cases. Thirteen distinct prompts were repeated across profiles. |

**A real example from the hosted check** · Royal Point 3 offered Chilli Paneer for ₹184 plus ₹29 delivery. The preview showed ₹213. Read the current preview aloud if the menu or fee differs.

## Demonstrate a refusal

Try `Show me veg biryani under 300` with the Delhi profile. If the catalog has no eligible match, Genie should explain that and leave the cart unchanged. A roll from a restaurant with “Biryani” in its name is still a roll.

If you prefer to stop before checkout, select **Change** and show the preview disappearing. If a connection drops after you confirm, check **Orders** before repeating the action.

## Questions reviewers often ask

**Why use MCP alongside REST?** The browser uses straightforward REST requests. MCP gives external clients and the chat runtime a shared catalog of typed actions. Both call the same services.

**What prevents duplicate orders?** The server binds a short-lived preview to the account and cart. A transaction claims it once. A unique order reference prevents reuse. The [concurrency test](../backend/tests/test_postgres_concurrency.py) checks eight competing calls.

**What happens above ₹2,000?** Chat asks for a second explicit confirmation. External clients must collect that consent before sending the high-value acknowledgment.

**What happens with an unknown allergen?** The app blocks ordering if a saved allergen cannot be verified. The dataset cannot establish real kitchen practices.

**How does the app remember a usual order?** It uses prior non-cancelled orders from that account. A fresh profile has no order history.

**What remains unverified?** Live Gemini quality, broad mobile coverage and behavior under sustained load. See the [audit](FINAL_AUDIT.md) for the evidence behind each claim.
