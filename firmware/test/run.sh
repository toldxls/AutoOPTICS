#!/usr/bin/env bash
# Run the firmware's logic on the Mac against a simulated ADC and thermal plant.
#
#   run.sh            every group, the protocol cases, and 8 random-use sessions
#   run.sh 200        the same with 200 random-use sessions (a few minutes)
#
# Each group is a separate run of the test program, so each one is a fresh boot.
set -euo pipefail
cd "$(dirname "$0")"
SWEEPS="${1:-8}"
DIR="$(mktemp -d)"
trap 'rm -rf "$DIR"' EXIT
OUT="$DIR/host_test"
c++ -std=c++17 -O1 -Wall -Wextra -Istubs -x c++ host_test.cpp -o "$OUT"

LOG="$DIR/log"
status=0
run_group() {
  echo "=== $* ==="
  "$OUT" "$@" | tee -a "$LOG" || status=1
}
for group in main bootfault bootnoadc wdt wrap revf revg revgnomon revh; do
  run_group "$group"
done
run_group protocol ../../tests/protocol-cases.tsv
for seed in $(seq 1 "$SWEEPS"); do
  run_group sweep "$seed"
done

passed=$(grep -c '^  ok  ' "$LOG" || true)
failed=$(grep -c '^  FAIL' "$LOG" || true)
echo
echo "total: $((passed + failed)) checks, $failed failed"
[ "$status" -eq 0 ] && [ "$failed" -eq 0 ]
