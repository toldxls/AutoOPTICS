#!/usr/bin/env bash
# Build the release downloads into dist/, each with its version in its name:
#   AutoOPTICS-Stage-<screen version>-Mac.zip       the screen with its macOS launcher
#   AutoOPTICS-Stage-<screen version>-Windows.zip   the screen with its Windows launcher
#   autooptics-firmware-<firmware version>.bin      the firmware, built
#
#   tools/package.sh                   all three downloads
#   tools/package.sh --screen-only     only the zips (no firmware toolchain needed)
#   tools/package.sh --firmware-only   only the firmware
#   tools/package.sh --for-test DIR    the zips, into DIR, from the files as they are now
#
# This only packages. Signing, testing, tagging and publishing are done by
# tools/release.sh (the screen) and tools/release-firmware.sh (the firmware),
# which call this. The page being packaged must be committed and must carry a
# valid update signature (app/index.html.sig), because running copies of the
# screen fetch exactly that page at the release tag and install it only if the
# signature checks out. --for-test skips both of those conditions, so that the
# tests can build and unpack the zips at any commit; nothing made that way is
# for publishing, and it never writes to dist/.
#
# Both zips unpack to a folder called "AutoOPTICS Stage". It has no version in
# its name on purpose: the screen updates itself, so the folder would soon be
# wrong about what is in it.
#
#   Mac:      AutoOPTICS Stage/
#               AutoOPTICS Stage.app     carries its own copy of the screen
#               READ ME FIRST.txt
#               LICENSE.txt
#   Windows:  AutoOPTICS Stage/
#               AutoOPTICS Stage.bat
#               app/                     the screen the launcher opens
#               READ ME FIRST.txt
#               LICENSE.txt
set -euo pipefail
cd "$(dirname "$0")/.."

WHAT=all; FOR_TEST=0; OUT=dist
case "${1:-}" in
  "") ;;
  --screen-only) WHAT=screen ;;
  --firmware-only) WHAT=firmware ;;
  --for-test) WHAT=screen; FOR_TEST=1; OUT="${2:-}"
              [ -n "$OUT" ] && [ -d "$OUT" ] || { echo "--for-test needs a folder that exists" >&2; exit 2; } ;;
  *) echo "usage: tools/package.sh [--screen-only | --firmware-only | --for-test DIR]" >&2; exit 2 ;;
esac

# Start clean, so that a refusal below never leaves an older download behind.
[ "$FOR_TEST" = 1 ] || { rm -rf dist; mkdir -p dist; }

VERSION="$(sed -n "s/.*BUILT_IN = '\([0-9][0-9.]*\)'.*/\1/p" app/index.html | head -1)"
[ -n "$VERSION" ] || { echo "could not read BUILT_IN from app/index.html" >&2; exit 1; }

# Everything that goes into the downloads must be what is committed.
SOURCES=(app "Mac/AutoOPTICS Stage.app" "Windows/AutoOPTICS Stage.bat"
         tools/release-readme-mac.txt tools/release-readme-windows.txt LICENSE firmware/autooptics)
DIRTY="$(git status --porcelain -- "${SOURCES[@]}")"
if [ -n "$DIRTY" ] && [ "$FOR_TEST" = 0 ]; then
  echo "refusing to package: these have uncommitted changes. Commit them first." >&2
  echo "$DIRTY" >&2
  exit 1
fi

if [ "$WHAT" != firmware ]; then
# The files that make up the screen: everything committed under app/.
# index.html.sig is the page's update signature.
PAGE_FILES=()
while IFS= read -r f; do PAGE_FILES+=("${f#app/}"); done < <(git ls-files app)
for f in index.html manifest.webmanifest index.html.sig; do
  [ -f "app/$f" ] && git ls-files --error-unmatch "app/$f" >/dev/null 2>&1 && continue
  echo "app/$f is missing or not committed" >&2
  [ "$f" = index.html.sig ] && echo "sign the page first: tools/release.sh does this" >&2
  exit 1
done
[ "$FOR_TEST" = 1 ] || node tools/sign-update.mjs verify >/dev/null || {
  echo "app/index.html.sig does not match app/index.html. Sign the page first: tools/release.sh does this." >&2
  exit 1
}

crlf() { awk '{ sub(/\r$/, ""); printf "%s\r\n", $0 }' "$1"; }   # Windows line endings, for Notepad
lf()   { awk '{ sub(/\r$/, ""); print }' "$1"; }

STAGE="$OUT/AutoOPTICS Stage"
rm -rf "$STAGE"

# Copy the screen into a folder, and make sure the page is byte-for-byte the signed one.
put_page() {
  local dest="$1" f
  for f in "${PAGE_FILES[@]}"; do
    mkdir -p "$(dirname "$dest/$f")"
    cp "app/$f" "$dest/$f"
  done
  cmp -s app/index.html "$dest/index.html" || { echo "the packed page differs from app/index.html" >&2; exit 1; }
}
zip_up() {
  rm -f "$OUT/$1"
  (cd "$OUT" && zip -q -r -X "$1" "AutoOPTICS Stage" -x "*.DS_Store")
  rm -rf "$STAGE"
}

# ---- Mac. The app carries its own copy of the page, so it still works if
# macOS runs a downloaded copy from a relocated path, or it is dragged elsewhere.
MAC_APP="$STAGE/AutoOPTICS Stage.app"
mkdir -p "$MAC_APP/Contents/MacOS"
cp "Mac/AutoOPTICS Stage.app/Contents/Info.plist" "$MAC_APP/Contents/"
cp "Mac/AutoOPTICS Stage.app/Contents/MacOS/launch" "$MAC_APP/Contents/MacOS/"
chmod 755 "$MAC_APP/Contents/MacOS/launch"
put_page "$MAC_APP/Contents/Resources/app"
lf tools/release-readme-mac.txt > "$STAGE/READ ME FIRST.txt"
lf LICENSE > "$STAGE/LICENSE.txt"
zip_up "AutoOPTICS-Stage-$VERSION-Mac.zip"

# ---- Windows. The launcher opens the app folder beside it.
mkdir -p "$STAGE"
cp "Windows/AutoOPTICS Stage.bat" "$STAGE/"
LC_ALL=C grep -q $'\r$' "$STAGE/AutoOPTICS Stage.bat" ||
  { echo "AutoOPTICS Stage.bat has lost its Windows line endings" >&2; exit 1; }
put_page "$STAGE/app"
crlf tools/release-readme-windows.txt > "$STAGE/READ ME FIRST.txt"
crlf LICENSE > "$STAGE/LICENSE.txt"
zip_up "AutoOPTICS-Stage-$VERSION-Windows.zip"

fi   # the zips

if [ "$WHAT" = screen ]; then
  [ "$FOR_TEST" = 1 ] && echo "screen version $VERSION, packed for the tests into $OUT" || { echo "screen version $VERSION (zips only, no firmware)"; ls -l dist; }
  exit 0
fi

firmware/flash.sh --build-only >/dev/null
FW="$(sed -n 's/^#define FW_VERSION "\(.*\)"/\1/p' firmware/autooptics/autooptics.ino)"
[ -n "$FW" ] || { echo "could not read FW_VERSION from the sketch" >&2; exit 1; }
# The file must say the same version inside as its name does outside.
LC_ALL=C grep -a -q "\"fw\":\"$FW\"" firmware/build/autooptics.ino.bin ||
  { echo "the built firmware does not report version $FW" >&2; exit 1; }
cp firmware/build/autooptics.ino.bin "dist/autooptics-firmware-$FW.bin"

[ "$WHAT" = firmware ] && echo "firmware $FW" || echo "screen version $VERSION, firmware $FW"
ls -l dist
