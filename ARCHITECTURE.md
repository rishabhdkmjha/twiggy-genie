# Twiggy Genie · Architecture

[README](README.md) · [Deployment](docs/DEPLOYMENT.md) · [Tests](docs/TESTING_GUIDE.md) · [Live API](https://twiggy-genie-api-p2kt.onrender.com/docs)

**One cart, three ways to order.** A customer can add a dish through the website, adjust it in chat and inspect the same cart through an authenticated Model Context Protocol (MCP) client. Each path uses the same Python services and the same user identity.

## From a click to a database write

```mermaid
flowchart TD
    Browser["Web browser"] -->|HTTPS| Next
    Client["External MCP client"] -->|Streamable HTTP| Next
    subgraph Render["One Render web service"]
        Next["Next.js · public port"] -->|REST and SSE| API["FastAPI · 127.0.0.1:8000"]
        Next -->|/mcp| MCP["MCP server"]
        API -->|Chat turn| Agent["Genie runtime and planner"]
        Agent -->|Loopback HTTP with caller token| MCP
        API -->|Direct web actions| Services["Commerce services"]
        MCP -->|Eight typed tools| Services
    end
    Services -->|SQLAlchemy| DB[("Neon PostgreSQL")]
```

[Next.js rewrites](frontend/next.config.mjs) forward API traffic in combined mode. [FastAPI](backend/app/main.py) hosts both the REST routes and the MCP server in a single Python process. Locally, the web app normally runs on port 3000 and connects directly to port 8000.

| Entry point | Responsibility | Implementation |
| --- | --- | --- |
| `/api/restaurants`, `/api/cart`, `/api/orders` | Direct actions from Browse, Cart and Orders | [REST routes](backend/app/api/routes.py) |
| `POST /api/chat` | Load the user's conversation and stream a turn | [Chat API](backend/app/api/chat.py) |
| `/mcp` | Authenticate the caller and dispatch typed tool calls | [MCP server](backend/app/mcp/server.py) |
| `GET /api/events` | Push changes to the signed-in user's orders | [Event bus](backend/app/services/events.py) |

## Who can place an order?

The public demo runs the [rule-based planner](backend/app/agents/rule_based.py). The [Gemini adapter](backend/app/agents/gemini.py) implements the same provider interface. Either provider can propose searches, edits and previews. The [runtime](backend/app/agents/runtime.py) reserves placement and cancellation for explicit commands.

```mermaid
sequenceDiagram
    actor U as Customer
    participant R as Chat runtime
    participant T as MCP tools
    participant D as Order service
    U->>R: Order a paneer dish
    R->>T: Search and add eligible dish
    R->>T: preview_order
    T->>D: Validate and save single-use preview
    D-->>R: Total, expiry and confirmation ID
    R-->>U: Show items, fees, delivery details and total
    U->>R: Confirm
    opt Total above ₹2,000
        R-->>U: Ask for a second confirmation
        U->>R: Confirm again
    end
    R->>T: place_order with stored ID
    T->>D: Recheck, claim preview and write order
    D-->>U: Order ID and status via chat
```

1. **Interpret the request.** The [policy](backend/app/agents/policy.py) distinguishes affirmation from a question, negation or edit. A vague reference can trigger a cart lookup and a clarifying question.
2. **Plan up to eight steps.** The provider sees six tools. The runtime withholds and blocks `place_order` and `cancel_order` during planning. It removes confirmation IDs, address fields and restaurant descriptions from compact tool results.
3. **Show a preview.** The server calculates the total. The runtime renders the preview and keeps its ID. A non-confirming follow-up clears the chat's pending confirmation. A bare “yes” with no pending preview can request a fresh preview, never immediate placement.
4. **Commit once.** The [order service](backend/app/services/orders.py) checks ownership, expiry, invalidation, prior use, the spending limit and any required acknowledgment. It recomputes the cart fingerprint from restaurant, line items, prices and totals before claiming the confirmation.

Direct REST and MCP clients must obtain consent themselves. The server verifies the confirmation and the high-value flag. Only the chat runtime observes the two separate replies.

## What the database guarantees

| Records | Why they exist |
| --- | --- |
| `users`, `auth_tokens` | Profile and identity. Passwords use Argon2id. The server stores digests of revocable bearer tokens. Default lifetimes are 30 days for regular accounts and seven days for evaluation accounts. |
| `restaurants`, `dishes` | Catalog, price, location and dietary metadata. The importer batches reads and updates existing IDs. |
| `carts`, `cart_items` | One cart per user and one restaurant per cart. A quantity of zero with replacement removes the line. |
| `confirmations` | A user-bound, single-use snapshot valid for ten minutes by default. A new preview, cart edit or profile change invalidates the old one. |
| `orders`, `order_items`, `order_events` | Order snapshots, a unique confirmation reference and a history of status changes. |
| `conversations` | The latest 60 stored message entries plus runtime state. The browser keeps a conversation ID in session storage and reloads the owner-checked transcript. |

On PostgreSQL, cart and checkout writes lock the account before the confirmation. A conditional update claims the confirmation, then the transaction creates the order and clears the cart. A unique order reference provides a second check against duplicates. See the [models](backend/app/models/__init__.py), [migrations](backend/migrations/versions) and [eight-request concurrency test](backend/tests/test_postgres_concurrency.py).

## How a dish qualifies

- **Diet and allergens.** [Guardrails](backend/app/services/guardrails.py) use saved preferences and menu metadata. An unknown saved allergen blocks ordering. Missing dish allergen data blocks a match for a user with allergies. Menu metadata cannot establish cross-contact.
- **Search.** [Catalog search](backend/app/services/catalog.py) can match restaurant names or dishes. Chat sets `dish_only` for dish queries so a restaurant called “Biryani Express” cannot make a roll count as biryani.
- **Price.** Search filters individual prices. Checkout includes delivery. An explicit request budget overrides the saved default. At the default settings, delivery is free from ₹400. Below that it costs `min(60, round(15 + 3 × km))` rupees.
- **Travel and availability.** [ETA](backend/app/services/eta.py) combines preparation, estimated road travel and handoff. Missing coordinates use a city centroid. Cross-city orders use a restaurant-city estimate. The dataset's `is_open` flag controls availability.

## Tracking and recovery

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED
    ACCEPTED --> PREPARING
    PREPARING --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED
    PLACED --> CANCELLED
    ACCEPTED --> CANCELLED
```

The [simulator](backend/app/services/simulator_task.py) advances orders for connected listeners. Reads also reconcile elapsed time using the [lifecycle rules](backend/app/services/lifecycle.py). Delivery is simulated.

Chat uses server-sent events (SSE) for tool activity and returns the final reply in one piece. The API saves conversation state before sending `done`. The [browser hook](frontend/hooks/useChat.ts) restores a pending preview only when the server still considers it active.

Keep one API worker while subscriptions live in process memory. A reconnect has no durable replay. After a dropped connection, check **Orders** and **Cart** before retrying. Concurrent turns in the same conversation can overwrite history.

[Deployment checks](docs/DEPLOYMENT.md) · [Engineering audit](docs/FINAL_AUDIT.md) · [Requirements and evidence](docs/REQUIREMENTS_MATRIX.md)
