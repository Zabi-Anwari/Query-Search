#!/usr/bin/env bash
# Development mode: the API (port 8000, restarted when a Python file changes) and the
# Vite dev server with hot reload (port 5173), which forwards /api to the API. Open http://localhost:5173.
# Ctrl+C stops both. Usage: bash scripts/dev.sh    (API_PORT=8001 WEB_PORT=5174 bash scripts/dev.sh)
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
require_setup
API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-5173}"

step "API on http://127.0.0.1:$API_PORT (restarts when a Python file changes)"
(cd "$BACKEND" && exec "$PY" -m api.dev --port "$API_PORT") &
API_PID=$!
trap 'kill "$API_PID" 2>/dev/null || true; echo "Stopped."' EXIT

step "Web app on http://localhost:$WEB_PORT (Ctrl+C stops both)"
cd "$FRONTEND"
API_PROXY_TARGET="http://127.0.0.1:$API_PORT" node node_modules/vite/bin/vite.js --port "$WEB_PORT" --strictPort
