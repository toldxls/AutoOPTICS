#!/usr/bin/env bash
# Cut a release of the firmware by itself, so that a firmware change does not
# need a new version of the screen.
#
#   tools/release-firmware.sh             test and build; stop before anything is published
#   tools/release-firmware.sh --publish   also tag, push and create the GitHub release
#
# The version is FW_VERSION in firmware/autooptics/autooptics.ino; the tag is
# "firmware-v" + that. The release's notes are the section
# "## Firmware <version>" of CHANGELOG.md, written and committed first.
#
# The release is never marked as the latest one: installed copies of the screen
# look at the latest release for screen updates (see tools/release-lib.sh).
set -euo pipefail
cd "$(dirname "$0")/.."

case "${1:-}" in ""|--publish) ;; *) echo "usage: tools/release-firmware.sh [--publish]" >&2; exit 2 ;; esac
VERSION="$(sed -n 's/^#define FW_VERSION "\(.*\)"/\1/p' firmware/autooptics/autooptics.ino | head -1)"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "could not read FW_VERSION" >&2; exit 1; }
TAG="firmware-v$VERSION"

[ "$(git rev-parse --abbrev-ref HEAD)" = main ] || { echo "releases are cut from main" >&2; exit 1; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "commit your changes first" >&2; git status --short --untracked-files=no >&2; exit 1; }
git rev-parse -q --verify "refs/tags/$TAG" >/dev/null && { echo "tag $TAG already exists; raise FW_VERSION in the sketch" >&2; exit 1; }
NOTES="$(mktemp)"; trap 'rm -f "$NOTES"' EXIT
tools/notes.sh "Firmware $VERSION" > "$NOTES"

echo "== tests"
FIRMWARE_TAG="$TAG" tools/test.sh --build

echo "== building firmware $VERSION"
tools/package.sh --firmware-only

if [ "${1:-}" != "--publish" ]; then
  echo
  echo "Ready. Nothing has been published. To publish: tools/release-firmware.sh --publish"
  exit 0
fi

. tools/release-lib.sh
BEFORE="$(latest_release)"
echo "== publishing $TAG (the latest release is $BEFORE and stays so)"
git tag "$TAG"
git push origin main "$TAG"
gh release create "$TAG" dist/*.bin --title "Firmware $VERSION" --notes-file "$NOTES" --latest=false
keep_latest "$BEFORE"
echo "published $TAG"
