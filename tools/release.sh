#!/usr/bin/env bash
# Cut a release of the screen. (The firmware is released by itself, with
# tools/release-firmware.sh.)
#
#   tools/release.sh             sign, test and package; stop before anything is published
#   tools/release.sh --publish   also tag, push and create the GitHub release
#
# The release's notes are the section "## Screen <version>" of CHANGELOG.md,
# which has to be written and committed first.
#
# The version is BUILT_IN in app/index.html; the tag is "v" + that. Running
# copies of the screen fetch app/index.html and app/index.html.sig at the tag
# and install it only if the signature checks out against the key they carry,
# so the signature is committed before the tag is made. The signing key is
# ~/.autooptics/update-signing-key.pem on the release machine. Keep a backup:
# without it, existing copies can no longer be updated automatically.
set -euo pipefail
cd "$(dirname "$0")/.."

case "${1:-}" in ""|--publish) ;; *) echo "usage: tools/release.sh [--publish]" >&2; exit 2 ;; esac
VERSION="$(sed -n "s/.*var BUILT_IN = '\([0-9][0-9.]*\)'.*/\1/p" app/index.html | head -1)"
TAG="v$VERSION"

[ "$(git rev-parse --abbrev-ref HEAD)" = main ] || { echo "releases are cut from main" >&2; exit 1; }
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "commit your changes first" >&2; git status --short --untracked-files=no >&2; exit 1; }
git rev-parse -q --verify "refs/tags/$TAG" >/dev/null && { echo "tag $TAG already exists; raise BUILT_IN in app/index.html" >&2; exit 1; }
NOTES="$(mktemp)"; trap 'rm -f "$NOTES"' EXIT
tools/notes.sh "Screen $VERSION" > "$NOTES"

echo "== signing the screen, version $VERSION"
node tools/sign-update.mjs sign
node tools/sign-update.mjs verify
if [ -n "$(git status --porcelain -- app/index.html.sig)" ]; then
  git add app/index.html.sig
  git commit -q -m "Sign screen $VERSION"
fi

echo "== tests"
REQUIRE_SIGNATURE=1 RELEASE_TAG="$TAG" tools/test.sh --build

echo "== packaging"
tools/package.sh --screen-only

if [ "${1:-}" != "--publish" ]; then
  echo
  echo "Ready. Nothing has been published. To publish: tools/release.sh --publish"
  exit 0
fi

echo "== publishing $TAG"
git tag "$TAG"
git push origin main "$TAG"
gh release create "$TAG" dist/*.zip --title "AutoOPTICS $VERSION" --notes-file "$NOTES" --latest
echo "published $TAG"
