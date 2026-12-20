#!/usr/bin/env bash
# Print one release's notes from CHANGELOG.md.
#   tools/notes.sh "Screen 0.9.1"
#   tools/notes.sh "Firmware 0.3.2"
# Fails if there is no such section or it is empty, which is how the release
# scripts refuse to publish a release nobody has written notes for.
set -euo pipefail
cd "$(dirname "$0")/.."
WHAT="${1:-}"
[ -n "$WHAT" ] || { echo "usage: tools/notes.sh \"Screen 1.2.3\" | \"Firmware 1.2.3\"" >&2; exit 2; }
TEXT="$(WHAT="$WHAT" awk '
  /^## / { if (found) exit; found = ($0 == "## " ENVIRON["WHAT"] || index($0, "## " ENVIRON["WHAT"] " (") == 1); next }
  found { print }' CHANGELOG.md)"
# Trim blank lines at both ends.
TEXT="$(printf '%s\n' "$TEXT" | sed -e '/./,$!d' | awk '{ lines[NR] = $0 } /./ { last = NR } END { for (i = 1; i <= last; i++) print lines[i] }')"
[ -n "$TEXT" ] || { echo "CHANGELOG.md has no notes under \"## $WHAT\". Write them there first." >&2; exit 1; }
printf '%s\n' "$TEXT"
