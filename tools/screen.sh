#!/usr/bin/env bash
# Open the stage screen (app/index.html) in Chrome or Edge, from a terminal.
# It is served from a fixed local address so the browser remembers the USB port
# permission and the saved tuning between sessions. Ctrl-C here to stop.
set -euo pipefail
cd "$(dirname "$0")/../app"
PORT=8765
URL="http://127.0.0.1:$PORT/"

BROWSER=""
for candidate in "/Applications/Google Chrome.app" "$HOME/Applications/Google Chrome.app" \
                 "/Applications/Microsoft Edge.app" "$HOME/Applications/Microsoft Edge.app"; do
  if [ -d "$candidate" ]; then BROWSER="$candidate"; break; fi
done
[ -n "$BROWSER" ] || { echo "Google Chrome or Microsoft Edge is needed; neither was found." >&2; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "python3 is needed to serve the screen." >&2; exit 1; }

if curl -s -o /dev/null --max-time 1 "$URL"; then
  # Something already answers there. Only use it if it is this very screen.
  if curl -fs --max-time 2 "${URL}index.html" | cmp -s - index.html; then
    echo "This screen is already being served at $URL; opening it."
    open -a "$BROWSER" "$URL"
    exit 0
  fi
  echo "Port $PORT is in use by another program, or by an older copy of this screen." >&2
  echo "Close that program (or the other copy's window and its server) and run this again." >&2
  exit 1
fi

( sleep 0.6; open -a "$BROWSER" "$URL" ) &
exec python3 -m http.server "$PORT" --bind 127.0.0.1
