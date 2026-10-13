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
# No model in the test copy. A scripted one answers each kind of call: an answer citing line 2,
# supported, one key point, a planted rewrite that the check finds wrong, and paraphrases graded
# as missing the key point on every odd try and covering it on every even one, and a report
# with one note, for the one round the sprint 6 test lets go badly.
export CT_SHARE_CORRECT=0
export CT_FAKE_REPLIES='[{"answer": "It continues on the second line.", "lines": [2]},
  {"supported": true}, {"key_points": ["The text continues on the second line."]},
  {"fact_changed_from": "second", "fact_changed_to": "third", "planted": "It continues on the third line."},
  {"correct_and_complete": false},
  {"labels": ["missing"], "contradictions": [], "hint": "Where does the text continue?"},
  {"labels": ["covered"], "contradictions": [], "hint": ""},
  {"strengths": ["You confirm correct answers with confidence."],
   "weaknesses": ["You doubted an answer that the passage supports."],
   "reading": ["Compare the answer with the line it cites."]}]'
test_app() { docker compose -p ct_harness_test "$@"; }
trap 'test_app down -v >/dev/null 2>&1' EXIT
test_app up -d --build --quiet-pull
for _ in $(seq 1 60); do curl -sf "$CT_HARNESS_URL/api/health" >/dev/null && break; sleep 1; done
(cd frontend && npx playwright test)
echo "All checks passed."
