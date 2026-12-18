#!/usr/bin/env bash
# Open the stage screen (app/index.html) in Chrome.
# It is served from a fixed local address so Chrome remembers the USB port
# permission and the saved tuning between sessions. Ctrl-C here to stop.
set -euo pipefail
cd "$(dirname "$0")/app"
PORT=8765
( sleep 0.6; open -a "Google Chrome" "http://127.0.0.1:$PORT/" ) &
exec python3 -m http.server "$PORT" --bind 127.0.0.1
