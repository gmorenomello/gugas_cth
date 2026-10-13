#!/bin/bash
# The whole pipeline, run locally: the same steps as .github/workflows/ci.yml plus the end-to-end test.
# Usage: ./check.sh         (add LIVE=1 to also run the tests that call a real Ollama)
set -euo pipefail
cd "$(dirname "$0")"

(cd backend && uv sync --frozen -q && uv run ruff check . && uv run ruff format --check . && uv run pytest -q)
[ "${LIVE:-}" = 1 ] && (cd backend && uv run pytest -q -m live)
(cd frontend && npm ci --silent && npm run -s lint && npm test --silent && npm run -s build)
docker compose up -d --build --quiet-pull
for _ in $(seq 1 60); do curl -sf http://127.0.0.1:8321/api/health >/dev/null && break; sleep 1; done
(cd frontend && npx playwright test)
echo "All checks passed."
