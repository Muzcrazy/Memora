#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
BACKEND_DIR="${PROJECT_ROOT}/backend"

HOST="${MEMORA_HOST:-127.0.0.1}"
PORT="${MEMORA_PORT:-8742}"

cd "${BACKEND_DIR}"
exec "${BACKEND_DIR}/.venv/bin/uvicorn" app.main:app --host "${HOST}" --port "${PORT}"
