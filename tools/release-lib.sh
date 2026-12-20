# Shared by the release scripts. Source it; do not run it.
#
# Copies of the screen that are already installed ask GitHub for the "latest"
# release and expect it to be a screen release (v1.2.3). A firmware or
# recordings release must therefore never become the latest one, or those
# copies stop seeing screen updates. Releases that are not the screen's are
# created with --latest=false, and this checks that GitHub agrees.
REPO_SLUG="$(gh repo view --json nameWithOwner -q .nameWithOwner)"
latest_release() { gh api "repos/$REPO_SLUG/releases/latest" -q .tag_name 2>/dev/null || true; }
# keep_latest <tag that was latest beforehand>
keep_latest() {
  local before="$1" now
  now="$(latest_release)"
  [ "$now" = "$before" ] && { echo "latest release is still $before"; return 0; }
  echo "the latest release changed from $before to $now; putting it back" >&2
  [ -n "$before" ] && gh release edit "$before" --latest >/dev/null
  now="$(latest_release)"
  [ "$now" = "$before" ] || { echo "COULD NOT put the latest release back to $before (it is $now). Fix this by hand at once: installed screens look there for updates." >&2; return 1; }
  echo "latest release is $before again"
}
