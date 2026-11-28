#!/usr/bin/env bash
# Run Okaeri locally: ./run.sh [port]
# Keys are read from okaeri/.env, then ~/ideas/.env (see okaeri/config.py and .env.example).
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements-dev.txt
fi
exec .venv/bin/uvicorn --factory okaeri.app:create --host "${HOST:-127.0.0.1}" --port "${1:-${PORT:-8200}}"
