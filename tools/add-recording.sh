#!/usr/bin/env bash
# Put a recording that is too big for the repository on GitHub, as a file of
# the "Recordings" release, and say where it went.
#
#   tools/add-recording.sh data/autooptics_20261219_123648.csv
#
# Small recordings (under 300 KB) can simply be committed in data/. Big ones
# would make every copy of the repository carry them for ever, so they go
# here; list each one in data/README.md. The file on disk is left alone.
set -euo pipefail
cd "$(dirname "$0")/.."
FILE="${1:-}"
[ -n "$FILE" ] && [ -f "$FILE" ] || { echo "usage: tools/add-recording.sh <file.csv>" >&2; exit 2; }
. tools/release-lib.sh
BEFORE="$(latest_release)"
if ! gh release view recordings >/dev/null 2>&1; then
  gh release create recordings --target main --latest=false --title "Recordings" \
    --notes "Recordings made on the stage that are too big to keep in the repository. \`data/README.md\` says what each one is. This isn't a version of anything: the screen and the firmware have their own releases."
fi
gh release upload recordings "$FILE"
keep_latest "$BEFORE"
echo "uploaded: https://github.com/$REPO_SLUG/releases/download/recordings/$(basename "$FILE")"
echo "Now list it in data/README.md."
