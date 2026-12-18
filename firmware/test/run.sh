#!/usr/bin/env bash
# Run the firmware's logic on the Mac against a simulated ADC and thermal plant.
set -euo pipefail
cd "$(dirname "$0")"
OUT="$(mktemp -d)/host_test"
c++ -std=c++17 -O1 -Wall -Wextra -Istubs -x c++ host_test.cpp -o "$OUT"
"$OUT"
