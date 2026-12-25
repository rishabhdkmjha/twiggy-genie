#!/usr/bin/env bash
# Production entrypoint: migrate -> ensure dataset -> serve. Safe to run on every boot.
set -euo pipefail
cd "$(dirname "$0")/.."
alembic upgrade head
python scripts/ensure_dataset.py
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips="*"
