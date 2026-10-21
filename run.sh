#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m uvicorn app.main:app --host "${PACEWISE_HOST:-127.0.0.1}" --port "${PACEWISE_PORT:-8000}"
