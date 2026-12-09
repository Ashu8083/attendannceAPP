#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://100.116.57.13:8000}"
VUS="${VUS:-20}"
RESULTS_DIR="${RESULTS_DIR:-load_tests/results}"
mkdir -p "$RESULTS_DIR"

echo "1) Checking server health at ${BASE_URL}/ ..."
curl -fsS "${BASE_URL}/" > /dev/null

echo "2) Capturing baseline Prometheus /metrics -> ${RESULTS_DIR}/metrics_before.txt"
curl -fsS "${BASE_URL}/metrics" > "${RESULTS_DIR}/metrics_before.txt"

echo "3) Cleaning any prior load-test attendance rows and refreshing JWT tokens..."
./.venv/bin/python -m load_tests.seed_multi_org_load_data --cleanup-attendance
./.venv/bin/python -m load_tests.seed_multi_org_load_data --export-tokens

echo "4) Running k6 Option 1 end-to-end test (BASE_URL=${BASE_URL}, VUS=${VUS})..."
set +e
BASE_URL="${BASE_URL}" VUS="${VUS}" k6 run \
  --summary-export "${RESULTS_DIR}/k6_summary.json" \
  load_tests/punch_load.js
K6_EXIT=$?
set -e

echo "5) Capturing post-run Prometheus /metrics -> ${RESULTS_DIR}/metrics_after.txt"
curl -fsS "${BASE_URL}/metrics" > "${RESULTS_DIR}/metrics_after.txt"

echo "6) Prometheus punch-in / punch-out counters & duration sums (after run):"
grep -E 'http_request_duration_seconds_(count|sum).*employee/attendance/(punch-in|punch-out)' "${RESULTS_DIR}/metrics_after.txt" || true

exit "$K6_EXIT"
