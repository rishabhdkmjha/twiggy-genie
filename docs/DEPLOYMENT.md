# Windows deployment checklist

Start with the ZIP extracted to a short path such as C:\Twiggy. Open PowerShell in the folder containing backend and frontend. All hosted steps are pending. Use synthetic accounts and addresses for demos.

## 1 · Rehearse locally

Install Python 3.12, Git and Node 22. Run in PowerShell. No activation or execution-policy changes needed.

~~~powershell
$env:PYTHONUTF8="1"
py -3.12 scripts/download_dataset.py
Set-Location backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts/import_dataset.py
$env:LLM_PROVIDER="rule-based"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
~~~

If downloading fails, pass the official ZIP path as a quoted argument to scripts/download_dataset.py. Check http://localhost:8000/ready. Keep that terminal open. In a second PowerShell at the project root run

~~~powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
~~~

Open http://localhost:3000. If a port is occupied, stop only your own previous server or select another port. For another API port set PORT and pass the same --port, update NEXT_PUBLIC_API_URL before starting Next. For a different web origin set CORS_ORIGINS before starting FastAPI.

## 2 · Publish source

- [ ] Create an empty private GitHub repository. Check organiser visibility rules before submitting. The ZIP excludes Git history. From the root run the following, replacing OWNER and REPO.

~~~powershell
git init -b main
git add .
git status --short
git ls-files dataset
~~~

Only dataset/.gitkeep belongs under dataset. Check the staged files for private configuration, local databases, tokens and personal data. Keep environment examples only. Then run

~~~powershell
git commit -m "Twiggy Genie submission"
git remote add origin https://github.com/OWNER/REPO.git
git push -u origin main
~~~

## 3 · Neon and Render

- [ ] Create a dedicated Neon project and copy the direct PostgreSQL URL from Connect. Preserve its TLS query parameters. Keep the URL in the hosting secret settings. Use a region near the API.
- [ ] In Render create a Blueprint from the repository. Check render.yaml. Alternatively use a Python web service at repo root, build with **pip install -r backend/requirements.txt**, start with **bash backend/scripts/start.sh**, health path **/health**. Use one worker. Leave PORT to Render and MCP_INTERNAL_URL unset.
- [ ] Supply DATABASE_URL, CORS_ORIGINS and GEMINI_API_KEY privately. Set GEMINI_MODEL to a function-calling model enabled for your account. Treat the example value as unverified. For an offline deployment select LLM_PROVIDER=rule-based and omit the Gemini key in a manual service. Keep HIGH_VALUE_THRESHOLD=2000.
- [ ] Check migration and import logs. Boot stops on import failure. If the provider cannot fetch data, import locally first. In backend/.env put DATABASE_URL on a single line using a text editor, run the two migration/import commands above, then remove the local secret setting and restart the service. Avoid sharing logs containing connection details.
- [ ] GET /health must return ok. Check /ready for ready after boot. It checks table counts and DB access. It does not test the LLM. Verify a real menu and an authenticated MCP call separately.

## 4 · Vercel and monitoring

- [ ] Import the same repo into Vercel. Choose frontend as root, Next.js, and set NEXT_PUBLIC_API_URL to the HTTPS API origin with no trailing slash or /api. Redeploy after changes. No private values belong in public variables.
- [ ] Set Render CORS_ORIGINS to the exact HTTPS frontend origin. Use a comma between origins. Confirm the browser sends requests to Render. Check signup, profile, preview, confirm, tracking, logout and mobile layout in a fresh window.
- [ ] In UptimeRobot add an HTTP(S) monitor for the backend /health and verify an alert contact. Choose an interval within plan limits. Use /ready before judging. A successful liveness probe cannot guarantee a warm service or working checkout. Allow time for cold starts.
- [ ] Check quotas, idle policies and billing controls before enabling external traffic. Persistent subscribers keep the simulator active. Use the offline planner for rehearsals. Set usage limits before exposing Gemini. Do not assume free hosting guarantees availability.

## 5 · Live acceptance

Use a disposable test profile. Obtain a bearer via POST /api/eval/token with body {"profile":{"diet":"veg","city":"Delhi","allergens":[]}}. Keep the response private. In MCP Inspector choose Streamable HTTP, your backend /mcp and Authorization bearer header. List exactly eight tools. Search, open a menu, add an eligible item, preview, confirm deliberately, track and cancel early. Confirm a second use of the same preview fails in the automated suite. Never put a real token into a screen recording.

For live AI, configure GEMINI_API_KEY and GEMINI_MODEL privately in the terminal environment. From backend run **.\\.venv\\Scripts\\python.exe scripts/check_gemini.py --e2e https://YOUR-API**. From repo root run **backend\\.venv\\Scripts\\python.exe evaluation/runner.py --provider gemini --base-url https://YOUR-API --limit 1**. Check usage and quota before repeating without --limit. The runner drives the agent locally against remote MCP. Also exercise hosted /api/chat through the web app. Record the model, date, URLs and observed numbers. Optional LLM_PRICE_IN_PER_M and LLM_PRICE_OUT_PER_M must match that model's USD rates.

Reference guides for [GitHub](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github), [Neon](https://neon.com/docs/connect/connect-from-any-app), [Render](https://render.com/docs/free), [Vercel](https://vercel.com/docs/environment-variables), [Gemini](https://ai.google.dev/gemini-api/docs/models) and [UptimeRobot](https://uptimerobot.com/).
