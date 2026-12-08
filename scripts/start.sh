#!/usr/bin/env bash
# Start Hikma: the web app and the API together on one port (default 8000).
# Builds the web app first if its sources changed. Stop with Ctrl+C.
# Usage: bash scripts/start.sh [--build]      PORT=8080 HOST=0.0.0.0 bash scripts/start.sh
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
require_setup
PORT="${PORT:-8000}"
HOST="${HOST:-127.0.0.1}"

if [[ "${1:-}" == "--build" ]] || web_build_stale; then
  step "Building the web app"
  build_web
fi

step "Starting Hikma at http://localhost:$PORT (Ctrl+C to stop)"
unset WEB_DIST   # serve frontend/dist
cd "$BACKEND"
exec "$PY" -m uvicorn api.main:app --host "$HOST" --port "$PORT"
