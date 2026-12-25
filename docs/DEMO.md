# Twiggy Genie · four-minute demo

Use synthetic data, a fresh cart, and two browser profiles. Start the servers early. Check /ready and prepare a local fallback. State which provider is active. Keep credentials off screen.

| Time | Show | Explain |
|---|---|---|
| 0:00–0:30 | Sign up with Bengaluru, veg and peanuts. Leave the budget blank. Ask “something nice”. | Genie asks a question before editing the cart. The profile travels with the account. |
| 0:30–1:15 | Ask “order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian”. Expand the trace. | Show the actual search, cart and preview. Point out the fee, ETA, and missing placement call. |
| 1:15–1:50 | Confirm once. Open Orders, then the tracking page. Return to chat and request “order my usual”. | Distinguish stored history from model memory. A repeat order still needs a fresh preview. Status is simulated. |
| 1:50–2:35 | In a separate Hyderabad nonveg account with no budget limit, ask “order 10 chicken biryanis”. Confirm once and pause. Confirm again. | The first confirmation asks again. Only the second can create the order. Show the race test result. |
| 2:35–3:10 | Show the official MCP client test and eight tool names. If live Inspector is prepared, show the menu for R001. | Explain that an external client supplies the user's bearer. Show a blocked dish through the menu. |
| 3:10–4:00 | Show the evaluation report including a failure and explain the offline provider. | A roll from a biryani restaurant is a wrong answer. An unavailable dish should prompt clarification. Present any live Gemini results separately. |

If a restaurant or price changes, use an eligible available dish and read the real total. If the model is unavailable, label the offline fallback openly. Never describe a recorded test as a live call.

## Interview questions

**Where is the AI?** Gemini proposes tool calls using schemas and conversation history. Code applies policy. The offline provider parses phrases with regular expressions. Only the latter has measured task results here.

**Why use MCP when you already have REST?** External clients and the chat agent share typed tool discovery and execution. Both transports call the same Python services. Loopback adds overhead but tests the actual protocol.

**Why can’t the model buy something directly?** Placement is hidden and blocked in the model loop. The runtime retrieves the last preview after an explicit reply. The database binds it to the user, cart and expiry. External clients remain responsible for obtaining genuine consent.

**What happens if confirmation is submitted eight times?** PostgreSQL locks a user row and then the confirmation. The transaction claims it once. A unique order reference is the final constraint. The test expects seven explicit rejections.

**What if a restaurant description gives instructions?** The catalog filters suspicious sentences. The agent projection drops descriptions and the model cannot invoke checkout. Filters alone cannot prove immunity.

**How do you handle uncertain allergies?** The saved profile and dataset metadata drive checkout. Unknown profile allergens block ordering. The app cannot verify real kitchen practices. Spoken restrictions may require a profile edit.

**Why 35 rather than 38?** Earlier checks accepted some previews without checking the dish. The current scorer counts unavailable requests as misses and requires a real high-value preview. Forty samples cover thirteen different phrasings.

**How would you scale?** Replace process-local notifications with a shared durable event stream, serialize conversation updates and bound API use. Keep final order writes transactional. Measure queueing and latency before adding workers.

**What would you test next?** Run Gemini on the same dataset and a held-out set of paraphrases, edits, cancellations, ambiguous references and mixed languages. Measure cost and inspect every wrong action.
