#!/usr/bin/env bash
# Production entrypoint: migrate -> ensure dataset -> serve. Safe to run on every boot.
set -euo pipefail
cd "$(dirname "$0")/.."
alembic upgrade head
python scripts/ensure_dataset.py
if [[ "${TWIGGY_COMBINED:-0}" == "1" ]]; then
  # Next serves the public port and proxies same-origin API and MCP traffic.
  PORT=8000 uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers &
  api_pid=$!
  cd ../frontend
  node node_modules/next/dist/bin/next start -H 0.0.0.0 -p "${PORT:-10000}" &
  web_pid=$!
  trap 'kill "$api_pid" "$web_pid" 2>/dev/null || true' EXIT
  trap 'exit 0' TERM INT
  wait -n "$api_pid" "$web_pid"
  exit 1
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips="*"
