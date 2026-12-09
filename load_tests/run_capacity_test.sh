#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://100.116.57.13:8000}"
PUNCH_STRESS_VUS="${PUNCH_STRESS_VUS:-60}"
RESULTS_DIR="${RESULTS_DIR:-load_tests/results}"
mkdir -p "$RESULTS_DIR"

echo "1) Checking server health at ${BASE_URL}/ ..."
curl -fsS "${BASE_URL}/" > /dev/null

echo "2) Cleaning prior attendance rows & refreshing tokens..."
./.venv/bin/python -m load_tests.seed_multi_org_load_data --cleanup-attendance
./.venv/bin/python -m load_tests.seed_multi_org_load_data --export-tokens

echo "3) Capturing Prometheus baseline -> ${RESULTS_DIR}/capacity_metrics_before.txt"
curl -fsS "${BASE_URL}/metrics" > "${RESULTS_DIR}/capacity_metrics_before.txt"

echo "4) Running Punch-In/Out High-Concurrency Stress Test (VUS=${PUNCH_STRESS_VUS}, 150 users)..."
set +e
BASE_URL="${BASE_URL}" VUS="${PUNCH_STRESS_VUS}" k6 run \
  --summary-export "${RESULTS_DIR}/k6_punch_stress_summary.json" \
  load_tests/punch_load.js
PUNCH_EXIT=$?
set -e

curl -fsS "${BASE_URL}/metrics" > "${RESULTS_DIR}/capacity_metrics_after_punch.txt"

echo "5) Refreshing tokens and running Authenticated API Capacity Ramp (25 -> 50 -> 100 -> 150 VUs)..."
./.venv/bin/python -m load_tests.seed_multi_org_load_data --export-tokens
set +e
BASE_URL="${BASE_URL}" k6 run \
  --summary-export "${RESULTS_DIR}/k6_api_ramp_summary.json" \
  load_tests/api_capacity_ramp.js
RAMP_EXIT=$?
set -e

curl -fsS "${BASE_URL}/metrics" > "${RESULTS_DIR}/capacity_metrics_after_ramp.txt"

echo "Done (punch_exit=${PUNCH_EXIT}, ramp_exit=${RAMP_EXIT})."
