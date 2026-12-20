#!/usr/bin/env bash
# The release zips: built the way tools/package.sh builds them, unpacked, and
# checked file by file. Run by tools/test.sh and by CI.
#
#   tests/package.sh          build into a temporary folder, check, tidy up
#   tests/package.sh DIR      the same, but leave the two zips in DIR (CI hands
#                             them to the Mac and Windows launcher tests)
#
# The zips are built with --for-test, which packs the files as they are now
# without asking for a commit or a valid update signature, so this works at
# any commit. Everything else about them is what a release would get.
set -uo pipefail
cd "$(dirname "$0")/.."

fail=0
ok()  { printf '  ok    %s\n' "$1"; }
bad() { printf '  FAIL  %s\n' "$1"; [ $# -gt 1 ] && printf '          %s\n' "$2"; fail=1; }
same_list() { if [ "$2" = "$3" ]; then ok "$1"; else bad "$1" "$(diff <(echo "$3") <(echo "$2") | grep '^[<>]' | sed 's/^</missing:/; s/^>/extra:  /' | tr '\n' ' ')"; fi; }

KEEP="${1:-}"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
OUT="${KEEP:-$WORK/zips}"; mkdir -p "$OUT"

if ! tools/package.sh --for-test "$OUT" >"$WORK/log" 2>&1; then
  bad "tools/package.sh builds the zips" "$(tail -3 "$WORK/log" | tr '\n' ' ')"; exit 1
fi
VERSION="$(sed -n "s/.*var BUILT_IN = '\([0-9][0-9.]*\)'.*/\1/p" app/index.html | head -1)"
MAC="$OUT/AutoOPTICS-Stage-$VERSION-Mac.zip"; WIN="$OUT/AutoOPTICS-Stage-$VERSION-Windows.zip"
[ -f "$MAC" ] && [ -f "$WIN" ] && ok "two zips, each named with the screen's version ($VERSION)" || { bad "two zips, each named with the screen's version ($VERSION)" "$(ls "$OUT" | tr '\n' ' ')"; exit 1; }
[ -z "$(ls -A "$OUT" | grep -v -x -e "$(basename "$MAC")" -e "$(basename "$WIN")")" ] && ok "and nothing else is left beside them" || bad "and nothing else is left beside them" "$(ls -A "$OUT" | tr '\n' ' ')"

PAGE="$(git ls-files app | sed 's|^app/||' | LC_ALL=C sort)"
files_in() { unzip -Z1 "$1" | grep -v '/$' | LC_ALL=C sort; }
want_mac="$( { echo "AutoOPTICS Stage/AutoOPTICS Stage.app/Contents/Info.plist"
               echo "AutoOPTICS Stage/AutoOPTICS Stage.app/Contents/MacOS/launch"
               echo "$PAGE" | sed 's|^|AutoOPTICS Stage/AutoOPTICS Stage.app/Contents/Resources/app/|'
               echo "AutoOPTICS Stage/LICENSE.txt"; echo "AutoOPTICS Stage/READ ME FIRST.txt"; } | LC_ALL=C sort)"
want_win="$( { echo "AutoOPTICS Stage/AutoOPTICS Stage.bat"
               echo "$PAGE" | sed 's|^|AutoOPTICS Stage/app/|'
               echo "AutoOPTICS Stage/LICENSE.txt"; echo "AutoOPTICS Stage/READ ME FIRST.txt"; } | LC_ALL=C sort)"

echo "the Mac zip"
same_list "holds the app with the whole screen inside it, a read-me and the licence, and nothing else" "$(files_in "$MAC")" "$want_mac"
mkdir -p "$WORK/mac" && unzip -q "$MAC" -d "$WORK/mac"
M="$WORK/mac/AutoOPTICS Stage"; APP="$M/AutoOPTICS Stage.app"
[ -x "$APP/Contents/MacOS/launch" ] && ok "the launcher can be run (its permission survives the zip)" || bad "the launcher can be run (its permission survives the zip)"
cmp -s "$APP/Contents/MacOS/launch" "Mac/AutoOPTICS Stage.app/Contents/MacOS/launch" && ok "the launcher is the one in the repository" || bad "the launcher is the one in the repository"
grep -A1 CFBundleExecutable "$APP/Contents/Info.plist" | grep -q '<string>launch</string>' && ok "the app is told to run it" || bad "the app is told to run it"
cmp -s "$APP/Contents/Resources/app/index.html" app/index.html && cmp -s "$APP/Contents/Resources/app/index.html.sig" app/index.html.sig &&
  ok "the page and its signature are byte for byte the repository's" || bad "the page and its signature are byte for byte the repository's"
LC_ALL=C grep -q $'\r' "$M/READ ME FIRST.txt" && bad "the read-me has Mac line endings" || ok "the read-me has Mac line endings"
grep -q 'Open Anyway' "$M/READ ME FIRST.txt" && ! grep -q 'Windows Batch File' "$M/READ ME FIRST.txt" && ok "and is the Mac one" || bad "and is the Mac one"

echo "the Windows zip"
same_list "holds the launcher, the screen in app/ beside it, a read-me and the licence, and nothing else" "$(files_in "$WIN")" "$want_win"
mkdir -p "$WORK/win" && unzip -q "$WIN" -d "$WORK/win"
W="$WORK/win/AutoOPTICS Stage"
cmp -s "$W/AutoOPTICS Stage.bat" "Windows/AutoOPTICS Stage.bat" && ok "the launcher is the one in the repository" || bad "the launcher is the one in the repository"
crlf_only() { [ "$(LC_ALL=C grep -c $'\r$' "$1")" = "$(grep -c '' "$1")" ]; }
crlf_only "$W/AutoOPTICS Stage.bat" && ok "every line of the launcher ends the Windows way" || bad "every line of the launcher ends the Windows way"
crlf_only "$W/READ ME FIRST.txt" && crlf_only "$W/LICENSE.txt" && ok "so do the read-me and the licence, for Notepad" || bad "so do the read-me and the licence, for Notepad"
cmp -s "$W/app/index.html" app/index.html && cmp -s "$W/app/index.html.sig" app/index.html.sig &&
  ok "the page and its signature are byte for byte the repository's" || bad "the page and its signature are byte for byte the repository's"
grep -q 'Extract All' "$W/READ ME FIRST.txt" && ! grep -q 'Open Anyway' "$W/READ ME FIRST.txt" && ok "and the read-me is the Windows one" || bad "and the read-me is the Windows one"

echo "both"
junk="$( { unzip -Z1 "$MAC"; unzip -Z1 "$WIN"; } | grep -e '\.DS_Store' -e '__MACOSX' -e '\.git' | head -3)"
[ -z "$junk" ] && ok "no Finder or git leftovers inside" || bad "no Finder or git leftovers inside" "$junk"
[ "$(stat -f%z "$MAC" 2>/dev/null || stat -c%s "$MAC")" -lt 400000 ] && [ "$(stat -f%z "$WIN" 2>/dev/null || stat -c%s "$WIN")" -lt 400000 ] && ok "each is under 400 KB" || bad "each is under 400 KB" "$(ls -l "$OUT" | tr '\n' ' ')"

echo
[ "$fail" = 0 ] && echo "release zip checks passed" || echo "RELEASE ZIP CHECKS FAILED"
exit "$fail"
