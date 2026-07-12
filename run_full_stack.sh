#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON="./.venv/Scripts/python.exe"
BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"
BACKEND_PORT="${BACKEND_PORT:-8000}"
API_URL="http://${BACKEND_HOST}:${BACKEND_PORT}"
HYBRID_MODE="${HSIE_LAUNCH_HYBRID:-false}"
export NO_PROXY="${NO_PROXY:-127.0.0.1,localhost}"
export no_proxy="${no_proxy:-127.0.0.1,localhost}"

if [[ ! -x "$PYTHON" ]]; then
  echo "Missing virtual environment Python at $PYTHON"
  echo "Create or refresh the repo virtual environment first."
  exit 1
fi

backend_pid=""
frontend_pid=""

cleanup() {
  if [[ -n "$frontend_pid" ]] && kill -0 "$frontend_pid" 2>/dev/null; then
    kill "$frontend_pid" 2>/dev/null || true
  fi
  if [[ -n "$backend_pid" ]] && kill -0 "$backend_pid" 2>/dev/null; then
    kill "$backend_pid" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

if [[ "${1:-}" == "--hybrid" ]]; then
  HYBRID_MODE="true"
fi

echo "Starting backend on ${BACKEND_HOST}:${BACKEND_PORT}"
if [[ "$HYBRID_MODE" == "true" ]]; then
  echo "Hybrid mode enabled for backend launch."
  HSIE_RUNTIME_MODE=hybrid \
  HSIE_LLM_PROVIDER_ENABLED=true \
  HSIE_LLM_STUB_MODE=false \
  HSIE_FORCE_DETERMINISTIC=false \
  HSIE_LLM_MODEL=auto \
  HSIE_LLM_TIMEOUT_SECONDS=45 \
  HSIE_LLM_MAX_RETRIES=0 \
  "$PYTHON" -m uvicorn app.main:app --app-dir backend --host "$BACKEND_HOST" --port "$BACKEND_PORT" &
else
  "$PYTHON" -m uvicorn app.main:app --app-dir backend --host "$BACKEND_HOST" --port "$BACKEND_PORT" &
fi
backend_pid=$!

echo "Waiting for backend health endpoint..."
for _ in $(seq 1 30); do
  if "$PYTHON" - <<'PY'
import sys
from urllib.request import urlopen

try:
    with urlopen("http://127.0.0.1:8000/health", timeout=1.0) as response:
        sys.exit(0 if response.status == 200 else 1)
except Exception:
    sys.exit(1)
PY
  then
    break
  fi
  sleep 1
done

echo "Starting frontend against ${API_URL}"
"$PYTHON" frontend/run_frontend.py --api-url "$API_URL" &
frontend_pid=$!

echo "Backend PID: $backend_pid"
echo "Frontend PID: $frontend_pid"
echo "Press Ctrl+C to stop both services."

wait "$frontend_pid"
