#!/usr/bin/env bash
# Build the two release downloads into dist/:
#   AutoOPTICS-Stage.zip      the screen with its macOS and Windows launchers
#   autooptics-firmware.bin   the firmware, built
#
#   tools/package.sh                 both downloads
#   tools/package.sh --screen-only   only the zip (no firmware toolchain needed)
#
# This only packages. Signing, testing, tagging and publishing are done by
# tools/release.sh, which calls this. The page being packaged must be committed
# and must carry a valid update signature (app/index.html.sig), because running
# copies of the screen fetch exactly that page at the release tag and install
# it only if the signature checks out.
#
# What unzips:
#   AutoOPTICS Stage/
#     READ ME FIRST.txt
#     Mac/AutoOPTICS Stage.app       carries its own copy of the screen
#     Windows/AutoOPTICS Stage.bat
#     Windows/app/                   the screen the Windows launcher opens
#     LICENSE.txt
set -euo pipefail
cd "$(dirname "$0")/.."

SCREEN_ONLY=0
case "${1:-}" in
  "") ;;
  --screen-only) SCREEN_ONLY=1 ;;
  *) echo "usage: tools/package.sh [--screen-only]" >&2; exit 2 ;;
esac

# Start clean, so that a refusal below never leaves an older download behind.
rm -rf dist

VERSION="$(sed -n "s/.*BUILT_IN = '\([0-9][0-9.]*\)'.*/\1/p" app/index.html | head -1)"
[ -n "$VERSION" ] || { echo "could not read BUILT_IN from app/index.html" >&2; exit 1; }

# Everything that goes into the downloads must be what is committed.
SOURCES=(app "Mac/AutoOPTICS Stage.app" "Windows/AutoOPTICS Stage.bat" tools/release-readme.txt LICENSE firmware/autooptics)
DIRTY="$(git status --porcelain -- "${SOURCES[@]}")"
if [ -n "$DIRTY" ]; then
  echo "refusing to package: these have uncommitted changes. Commit them first." >&2
  echo "$DIRTY" >&2
  exit 1
fi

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
node tools/sign-update.mjs verify >/dev/null || {
  echo "app/index.html.sig does not match app/index.html. Sign the page first: tools/release.sh does this." >&2
  exit 1
}

crlf() { awk '{ sub(/\r$/, ""); printf "%s\r\n", $0 }' "$1"; }   # Windows line endings, for Notepad

STAGE="dist/AutoOPTICS Stage"
MAC_APP="$STAGE/Mac/AutoOPTICS Stage.app"
mkdir -p "$MAC_APP/Contents/MacOS" "$MAC_APP/Contents/Resources/app" "$STAGE/Windows/app"
cp "Mac/AutoOPTICS Stage.app/Contents/Info.plist" "$MAC_APP/Contents/"
cp "Mac/AutoOPTICS Stage.app/Contents/MacOS/launch" "$MAC_APP/Contents/MacOS/"
chmod 755 "$MAC_APP/Contents/MacOS/launch"
for f in "${PAGE_FILES[@]}"; do
  # The Mac app carries its own copy of the page, so it still works if macOS
  # runs a downloaded copy from a relocated path.
  for dest in "$MAC_APP/Contents/Resources/app" "$STAGE/Windows/app"; do
    mkdir -p "$(dirname "$dest/$f")"
    cp "app/$f" "$dest/$f"
  done
done
cp "Windows/AutoOPTICS Stage.bat" "$STAGE/Windows/"
crlf tools/release-readme.txt > "$STAGE/READ ME FIRST.txt"
crlf LICENSE > "$STAGE/LICENSE.txt"

# The packed page must be byte-for-byte the signed one.
cmp -s app/index.html "$STAGE/Windows/app/index.html" && cmp -s app/index.html "$MAC_APP/Contents/Resources/app/index.html" ||
  { echo "the packed page differs from app/index.html" >&2; exit 1; }
LC_ALL=C grep -q $'\r$' "$STAGE/Windows/AutoOPTICS Stage.bat" ||
  { echo "AutoOPTICS Stage.bat has lost its Windows line endings" >&2; exit 1; }

(cd dist && zip -q -r -X AutoOPTICS-Stage.zip "AutoOPTICS Stage" -x "*.DS_Store")
rm -rf "$STAGE"

if [ "$SCREEN_ONLY" = 1 ]; then
  echo "screen version $VERSION (zip only, no firmware)"
  ls -l dist
  exit 0
fi

firmware/flash.sh --build-only >/dev/null
cp firmware/build/autooptics.ino.bin dist/autooptics-firmware.bin
FW="$(sed -n 's/^#define FW_VERSION "\(.*\)"/\1/p' firmware/autooptics/autooptics.ino)"

echo "screen version $VERSION, firmware $FW"
echo "this release is tagged v$VERSION (tools/release.sh does the tagging)"
ls -l dist
