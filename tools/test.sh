#!/usr/bin/env bash
# Run every automated check the project has. Nothing here touches a board.
#   tools/test.sh           static checks, firmware simulation, screen tests, the release
#                           zips, the Mac launcher
#                           (the Windows launcher's tests need Windows: CI runs them)
#   tools/test.sh --build   also compile the firmware for the Feather (needs arduino-cli)
set -uo pipefail
cd "$(dirname "$0")/.."
status=0
run() { echo; echo "=== $1 ==="; shift; "$@" || { status=1; echo ">>> FAILED"; }; }

run "static checks" tests/checks.sh
run "firmware against a simulated ADC and stage" firmware/test/run.sh
if [ -x tests/screen/run.sh ]; then run "screen in headless Chrome" tests/screen/run.sh
else echo; echo ">>> tests/screen/run.sh is missing"; status=1; fi
run "release zips" tests/package.sh
run "Mac launcher" tests/launchers/mac.sh
if [ "${1:-}" = "--build" ]; then run "firmware build for the Feather" firmware/flash.sh --build-only; fi

echo
[ "$status" = 0 ] && echo "ALL TESTS PASSED" || echo "SOME TESTS FAILED"
exit "$status"
