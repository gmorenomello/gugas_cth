#!/bin/bash
# The whole pipeline, run locally: the same steps as .github/workflows/ci.yml plus the end-to-end test.
# Usage: ./check.sh         (add LIVE=1 to also run the tests that call a real Ollama)
set -euo pipefail
cd "$(dirname "$0")"

(cd backend && uv sync --frozen -q && uv run ruff check . && uv run ruff format --check . && uv run pytest -q)
[ "${LIVE:-}" = 1 ] && (cd backend && uv run pytest -q -m live)
(cd frontend && npm ci --silent && npm run -s lint && npm test --silent && npm run -s build)
# The end-to-end test gets its own copy of the app and its own empty data volume,
# so it never touches the sessions in the copy you actually use.
export CT_HARNESS_PORT=8322 CT_HARNESS_URL=http://127.0.0.1:8322
# No model in the test copy: every answer cites line 2, and every check passes.
export CT_FAKE_REPLIES='[{"answer": "It continues on the second line.", "lines": [2]}, {"supported": true}]'
test_app() { docker compose -p ct_harness_test "$@"; }
trap 'test_app down -v >/dev/null 2>&1' EXIT
test_app up -d --build --quiet-pull
for _ in $(seq 1 60); do curl -sf "$CT_HARNESS_URL/api/health" >/dev/null && break; sleep 1; done
(cd frontend && npx playwright test)
echo "All checks passed."
