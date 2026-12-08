#!/usr/bin/env bash
# One-time setup: Python environment, packages, the web app's packages, and the model.
# Safe to run again. Usage: bash scripts/setup.sh   (PYTHON=python3.12 bash scripts/setup.sh)
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
PYTHON="${PYTHON:-python3}"

step "Python environment"
if [[ -x "$PY" ]]; then
  echo "Using the existing .venv"
else
  "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
    || { echo "Python 3.11 or newer is needed. Set PYTHON to its path." >&2; exit 1; }
  "$PYTHON" -m venv "$VENV"
  resolve_python
fi

step "Python packages (engine, API, tests, notebook)"
"$PY" -m pip install --quiet --upgrade pip
"$PY" -m pip install --quiet -e "$BACKEND[api,dev,notebook]"

step "Web app packages"
if [[ -d "$FRONTEND/node_modules" ]]; then
  (cd "$FRONTEND" && npm install --no-audit --no-fund)
else
  (cd "$FRONTEND" && npm ci --no-audit --no-fund)
fi

step "Model $MODEL (downloaded once, then loaded from the local cache)"
"$PY" -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('$MODEL'); print('Model ready.')"

step "Building the web app"
build_web

printf '\nSetup finished. Start Hikma with:  bash scripts/start.sh\n'
