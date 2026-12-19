#!/usr/bin/env bash
# Screen tests: drives app/index.html in headless Chrome against a pretend
# board and a pretend release server. One line per check; exits non-zero if
# any check fails. Needs Node 20+ and Chrome or Chromium, and nothing else.
#   tests/screen/run.sh            everything
#   tests/screen/run.sh matches    only tests whose name contains "matches"
#   CHROME=/path/to/chrome tests/screen/run.sh
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v node >/dev/null 2>&1; then
  echo "screen tests need Node.js (version 20 or newer)" >&2
  exit 2
fi
major="$(node -p 'process.versions.node.split(".")[0]')"
if [ "$major" -lt 20 ]; then
  echo "screen tests need Node.js 20 or newer; this is $(node --version)" >&2
  exit 2
fi
exec node run.mjs "$@"
