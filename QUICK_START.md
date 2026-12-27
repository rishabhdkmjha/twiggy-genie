# Twiggy Genie · Quick start

[README](README.md) · [Windows setup](docs/WINDOWS_SETUP_GUIDE.md) · [Four-minute demo](docs/DEMO.md)

**Want to see the app first?** [Open Twiggy Genie](https://twiggy-genie-api-p2kt.onrender.com/). No installation or model key is required. Allow a minute for the free instance to wake up.

## Try a complete order

Use a fictional account, choose **Delhi** and **veg**, and leave the budget blank for this example. The demo simulates checkout and delivery. It never dispatches food or takes payment.

| In Genie | What to look for |
| --- | --- |
| `Show me paneer` | Compare dishes, prices, restaurants and ETAs. The cart stays empty. |
| `Order a paneer dish` | Check the item, fee, address and total in the preview. |
| `Make it two` | Check the revised quantity and total. The old preview is no longer valid. |
| **Confirm order** | Follow the simulated order in **Orders**. Select **Change** instead if you want to keep editing. |

Use **Profile** to save your diet and allergens before searching. The catalog cannot verify kitchen cross-contact. Use **Browse** to compare menus manually.

## Run your own copy

Install Python 3.12, Node.js 22 and Git. [Clone the repo and follow the two-terminal setup](README.md#run-locally), or use the [Windows walkthrough](docs/WINDOWS_SETUP_GUIDE.md) for PowerShell commands and restart instructions.

| Open locally | Purpose | Expected result |
| --- | --- | --- |
| [Port 3000](http://localhost:3000/) | Website | Login or chat |
| [Port 8000 · docs](http://localhost:8000/docs) | API explorer | Swagger UI |
| [Port 8000 · health](http://localhost:8000/health) | API liveness | `{"status":"ok"}` |
| [Port 8000 · ready](http://localhost:8000/ready) | Database and menu counts | `{"status":"ready"}` |

> [!TIP]
> Seeing **Not Found** at `/api` or `localhost:8000/`? Open the website on port 3000. The API uses paths such as `/api/restaurants`. The hosted website and API share one domain.

## Pick your next step

- **Reviewers** can follow the [demo script](docs/DEMO.md) and [requirements matrix](docs/REQUIREMENTS_MATRIX.md).
- **Developers** can trace [how checkout works](ARCHITECTURE.md) or [connect an MCP client](README.md#connect-an-mcp-client).
- **Maintainers** can check the [handover](PROJECT_HANDOVER.md) and [release guide](docs/DEPLOYMENT.md).
