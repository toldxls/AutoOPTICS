#!/usr/bin/env bash
# Build the two release downloads into dist/:
#   AutoOPTICS-Stage.zip      the screen with its macOS and Windows launchers
#   autooptics-firmware.bin   the firmware, built
#
# The screen updates itself by fetching app/index.html at the tag of the latest
# GitHub release and checking that the version inside matches the tag. So a
# release must be tagged v<version>, with <version> being BUILT_IN in
# app/index.html. This script prints that version; tag with it:
#
#   tools/package.sh
#   git tag v0.3.0 && git push origin main v0.3.0
#   gh release create v0.3.0 dist/AutoOPTICS-Stage.zip dist/autooptics-firmware.bin
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="$(sed -n "s/.*var BUILT_IN = '\([0-9.]*\)'.*/\1/p" app/index.html | head -1)"
[ -n "$VERSION" ] || { echo "could not read BUILT_IN from app/index.html" >&2; exit 1; }

rm -rf dist
STAGE="dist/AutoOPTICS Stage"
mkdir -p "$STAGE/app" "$STAGE/AutoOPTICS Stage.app/Contents/Resources/app"
cp -R "AutoOPTICS Stage.app/Contents/Info.plist" "$STAGE/AutoOPTICS Stage.app/Contents/"
mkdir -p "$STAGE/AutoOPTICS Stage.app/Contents/MacOS"
cp "AutoOPTICS Stage.app/Contents/MacOS/launch" "$STAGE/AutoOPTICS Stage.app/Contents/MacOS/"
# The app carries its own copy of the page so it still works if macOS runs a
# downloaded copy from a relocated path.
cp app/index.html "$STAGE/AutoOPTICS Stage.app/Contents/Resources/app/"
cp app/index.html "$STAGE/app/"
cp "AutoOPTICS Stage.bat" LICENSE "$STAGE/"
sed 's/$/\r/' tools/release-readme.txt > "$STAGE/READ ME FIRST.txt"
(cd dist && zip -q -r -X AutoOPTICS-Stage.zip "AutoOPTICS Stage" -x "*.DS_Store")
rm -rf "$STAGE"

firmware/flash.sh --build-only >/dev/null
cp firmware/build/autooptics.ino.bin dist/autooptics-firmware.bin
FW="$(sed -n 's/^#define FW_VERSION "\(.*\)"/\1/p' firmware/autooptics/autooptics.ino)"

echo "screen version $VERSION, firmware $FW"
echo "tag this release v$VERSION"
ls -l dist
