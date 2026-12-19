#!/usr/bin/env bash
# Publish the screen as an installable web app: push the contents of app/ to
# the gh-pages branch of a remote, for GitHub Pages to serve.
#
#   tools/publish-site.sh [remote]      (default remote: site)
#
# NOT SET UP YET. The site needs an address of its own. Do not serve it from a
# host that also serves other sites (for example a personal <user>.github.io
# that already hosts other projects): browsers treat everything on one host as
# one site, so saved settings, cached files and the USB serial permission would
# be shared with those other sites. Use a separate organization's Pages or a
# custom domain, add it as the "site" remote, and run this only when cutting a
# release, after committing.
set -euo pipefail
cd "$(dirname "$0")/.."
REMOTE="${1:-site}"
if ! git remote get-url "$REMOTE" >/dev/null 2>&1; then
  echo "no git remote called '$REMOTE'; see the note at the top of this script" >&2
  exit 1
fi
if [ -n "$(git status --porcelain -- app)" ]; then
  echo "app/ has uncommitted changes; commit them first" >&2
  exit 1
fi
# Copies of the screen install an update only if its signature checks out, so
# never publish a page whose signature is missing or out of date.
if [ ! -f app/index.html.sig ] || ! node tools/sign-update.mjs verify >/dev/null; then
  echo "app/index.html.sig is missing or does not match app/index.html; tools/release.sh signs it" >&2
  exit 1
fi
git subtree push --prefix app "$REMOTE" gh-pages
echo "published app/ at $(git rev-parse --short HEAD) to $REMOTE gh-pages"
