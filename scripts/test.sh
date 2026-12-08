#!/usr/bin/env bash
# The full check: backend tests, web app tests, type check and production build.
# Every part runs; the script ends with a summary and fails if any part failed.
# Usage: bash scripts/test.sh [--fast]    (--fast skips the tests that load the real model)
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
require_setup
set +e   # run every part, then report

PYTEST_ARGS=(-m pytest -q)
[[ "${1:-}" == "--fast" ]] && PYTEST_ARGS+=(-m "not model")

declare -a NAMES=() CODES=()
run_part() {
  local name="$1" folder="$2"; shift 2
  step "$name"
  (cd "$folder" && "$@")
  NAMES+=("$name"); CODES+=("$?")
}

run_part "Backend tests (pytest)" "$BACKEND" "$PY" "${PYTEST_ARGS[@]}"
run_part "Web app tests (vitest)" "$FRONTEND" npm test --silent
run_part "Type check and production build" "$FRONTEND" npm run build --silent

echo
failed=0
for i in "${!NAMES[@]}"; do
  if [[ "${CODES[$i]}" == 0 ]]; then printf '  \033[32mpassed\033[0m  %s\n' "${NAMES[$i]}"
  else printf '  \033[31mFAILED\033[0m  %s\n' "${NAMES[$i]}"; failed=1; fi
done
[[ $failed == 0 ]] && printf '\nEverything passed.\n'
exit $failed
