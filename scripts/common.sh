# Shared helpers for the bash scripts (macOS, Linux, and Git Bash on Windows).

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
VENV="$ROOT/.venv"
MODEL="sentence-transformers/all-MiniLM-L6-v2"

# .venv/bin/python on macOS and Linux, .venv/Scripts/python.exe on Windows.
resolve_python() {
  if [[ -x "$VENV/bin/python" ]]; then PY="$VENV/bin/python"; else PY="$VENV/Scripts/python.exe"; fi
}
resolve_python

step() { printf '\n\033[32m==> %s\033[0m\n' "$1"; }

require_setup() {
  [[ -x "$PY" ]] || { echo "The Python environment is missing. Run scripts/setup.sh first." >&2; exit 1; }
  [[ -d "$FRONTEND/node_modules" ]] || { echo "The web app's packages are missing. Run scripts/setup.sh first." >&2; exit 1; }
}

# Succeeds when frontend/dist is missing or older than any source file of the web app.
web_build_stale() {
  local index="$FRONTEND/dist/index.html"
  [[ -f "$index" ]] || return 0
  [[ -n "$(find "$FRONTEND/src" "$FRONTEND/public" "$FRONTEND/index.html" "$FRONTEND/package.json" \
            "$FRONTEND/vite.config.ts" -newer "$index" -print -quit)" ]]
}

build_web() { (cd "$FRONTEND" && npm run build); }
