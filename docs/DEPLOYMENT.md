# Twiggy Genie · Deployment and operations

[Twiggy Genie](../README.md) · [Quick start](../QUICK_START.md) · [Architecture](../ARCHITECTURE.md) · [Testing](../docs/TESTING_GUIDE.md) · [Live demo](https://twiggy-genie-api-p2kt.onrender.com/)

**Current topology** · One Render web service serves the Next.js app and FastAPI on the same public domain. A Neon PostgreSQL database holds the catalog, profiles, carts, conversations and simulated orders. This setup works without a separate Vercel deployment.

[Open the app](https://twiggy-genie-api-p2kt.onrender.com/) · [API docs](https://twiggy-genie-api-p2kt.onrender.com/docs) · [Health](https://twiggy-genie-api-p2kt.onrender.com/health) · [Readiness](https://twiggy-genie-api-p2kt.onrender.com/ready)

## What starts where

```mermaid
flowchart LR
    A["GitHub main"] --> B["Render build"]
    B --> C["Migrate and check catalog"]
    C --> D["Next.js on public PORT"]
    D -->|API and MCP| E["Uvicorn on loopback 8000"]
    E --> F[("Neon PostgreSQL")]
```

| Source of truth | What it controls |
| --- | --- |
| [render.yaml](../render.yaml) | Service plan, Python and Node versions, build commands, environment and health check |
| [start.sh](../backend/scripts/start.sh) | Migrations, dataset import, process startup and shutdown |
| [next.config.mjs](../frontend/next.config.mjs) | Same-origin browser requests and forwarding to FastAPI |
| [ensure_dataset.py](../backend/scripts/ensure_dataset.py) | Catalog counts and the first import |

## Deploy a separate copy

1. **Rehearse locally.** Run the [local setup](../README.md#run-locally) and check the [test guide](TESTING_GUIDE.md). Use a dedicated database for each environment.
2. **Prepare PostgreSQL.** Create a Neon project and obtain a direct connection string. Preserve its TLS query parameters. Store the URL privately as `DATABASE_URL` in the hosting settings.
3. **Connect GitHub.** Create a Render Blueprint from your copy of the repository. Keep the root at the repository level so the build can access both applications and the dataset script. Review the proposed plan, usage allowances and billing controls before applying.
4. **Build both applications.** The blueprint installs Python dependencies, runs `npm ci --include=dev` and builds Next.js. Set `TWIGGY_COMBINED=1` for both build and runtime. Changing only the runtime setting leaves the existing browser bundle unchanged.
5. **Start the service.** Render runs `bash backend/scripts/start.sh`. Startup migrates the database, checks the catalog and starts both processes. Give the public port to Next.js. The API and internal MCP client use port 8000 on loopback.
6. **Verify the release.** Check the deployed commit, then complete the acceptance steps below. A healthy Python process alone cannot confirm that the frontend was built correctly.

### Configuration checklist

| Variable | Combined deployment |
| --- | --- |
| `DATABASE_URL` | Required private PostgreSQL URL. Never place this in a public browser variable. |
| `TWIGGY_COMBINED` | `1` activates same-origin routing and the two-process startup script. |
| `LLM_PROVIDER` | `rule-based` for the public demo. No model key required. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Only for optional Gemini use. Verify model access and spending limits first. |
| `DATASET_DIR` | `../dataset` relative to the backend directory. |
| `PORT` | Supplied by the host. Leave `MCP_INTERNAL_URL` unset for loopback. |

<details>
<summary><strong>Alternative · Serve the frontend separately</strong></summary>

For a separate Next.js host such as Vercel, set the frontend root to `frontend` and leave `TWIGGY_COMBINED` unset on both services. Set `NEXT_PUBLIC_API_URL` to the HTTPS API origin without a trailing slash or `/api`. Rebuild the frontend. Set `CORS_ORIGINS` on the backend to the exact web origin. The API-only startup branch listens directly on the host's public port.

This is an optional configuration. The public demo uses the combined deployment.

</details>

## Release acceptance

| Check | Expected result |
| --- | --- |
| `GET /health` | HTTP 200 and `{"status":"ok"}`. No database query. |
| `GET /ready` | HTTP 200 and `{"status":"ready"}`. Counts meet the 120 restaurant and 3,000 dish thresholds. |
| `GET /` and `GET /signup` | The website loads and signup offers six cities. |
| `GET /docs` | Swagger UI loads the [OpenAPI document](https://twiggy-genie-api-p2kt.onrender.com/openapi.json). |
| `GET /mcp` without a token | HTTP 401. Use an [authenticated client](../README.md#connect-an-mcp-client) to list the eight tools. |
| Synthetic profile | Search, preview, edit the cart and reload chat. A stale preview must lose its confirmation control. |

The public host is `https://twiggy-genie-api-p2kt.onrender.com`. Replace it with your own origin when checking a separate deployment. For a quick read-only check in PowerShell, run the following.

```powershell
$base = "https://twiggy-genie-api-p2kt.onrender.com"
Invoke-RestMethod "$base/health"
Invoke-RestMethod "$base/ready"
(Invoke-RestMethod "$base/openapi.json").info
```

## If something goes wrong

| Symptom | First action |
| --- | --- |
| First request stalls | Allow the free instance to wake up. Check build and startup logs before retrying a write. |
| No port detected | Inspect migration and catalog logs. The ports open after import. Verify database connectivity and dataset access. |
| `/health` works but `/ready` fails | Check database access, schema revision and catalog counts. Avoid clearing a live database to force a reimport. |
| `/login` returns 404 | Verify the deployed revision, Next.js build and combined-mode flag. |
| `/api` returns 404 | Use an actual route such as `/api/restaurants` with authentication. |
| Chat works but updates stop | Check event streaming, reconnect and consult Orders. The event bus is local to one API worker. |

For a failed rollout, record the failing commit and restore the last known working application revision after checking schema compatibility. A code rollback does not undo database migrations. Keep a database recovery point before schema changes.

[Testing guide](TESTING_GUIDE.md) · [Maintainer handover](../PROJECT_HANDOVER.md) · [Release evidence](FINAL_AUDIT.md)
