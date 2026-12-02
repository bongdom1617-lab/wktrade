#!/bin/bash
set -euo pipefail
backend_python="${BACKEND_PYTHON:-/opt/wktrade-venv/bin/python}"
export GATEWAY_PORT="${PORT:-10000}"
# Only the gateway is exposed. Both application workers remain on loopback.
export GATEWAY_HOST="${GATEWAY_HOST:-127.0.0.1}"
"$backend_python" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 &
backend=$!
HOSTNAME=127.0.0.1 PORT=3000 node "${WKTRADE_FRONTEND_DIR:-standalone}/server.js" &
frontend=$!
node gateway/server.mjs &
gateway=$!
cleanup() {
  kill "$backend" "$frontend" "$gateway" 2>/dev/null || true
  wait "$backend" "$frontend" "$gateway" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 0' TERM INT
wait -n "$backend" "$frontend" "$gateway"
