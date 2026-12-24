#!/usr/bin/env bash
# For CI: re-run the jobs of a run that is red only because GitHub never found
# a machine for them. (.github/workflows/rerun.yml calls this when a CI run
# ends.)
#
#   tools/ci-rerun.sh <owner/repo> <run id> <attempt> [--dry-run]
#
# A job counts as "never got a machine" when it was cancelled before its first
# step and GitHub's own note on it says no runner took it. That is what the Mac
# launcher's job does when GitHub is short of Macs. If anything else went wrong
# in the run, a test that really failed or a run somebody cancelled by hand,
# nothing is re-run: a real failure should stay red.
#
# It gives up after MOST_ATTEMPTS attempts of the run (4 unless set), counting
# the first one and any made by hand.
set -euo pipefail

[ $# -ge 3 ] || { echo "usage: tools/ci-rerun.sh <owner/repo> <run id> <attempt> [--dry-run]" >&2; exit 2; }
REPO="$1"; RUN="$2"; ATTEMPT="$3"; DRY="${4:-}"
MOST="${MOST_ATTEMPTS:-4}"

# One line per job that did not pass: id, how it ended, steps run, name.
NOT_PASSED="$(gh api "repos/$REPO/actions/runs/$RUN/attempts/$ATTEMPT/jobs?per_page=100" --jq '
  .jobs[] | select(.conclusion != "success" and .conclusion != "skipped")
          | [.id, (.conclusion // "unfinished"), (.steps | length), .name] | @tsv')"

if [ -z "$NOT_PASSED" ]; then
  echo "Every job in attempt $ATTEMPT passed. Nothing to re-run."
  exit 0
fi

STARVED=0
while IFS=$'\t' read -r id how steps name; do
  if [ "$how" != cancelled ] || [ "$steps" != 0 ]; then
    echo "\"$name\" ended as $how after $steps steps. That's a real result, so nothing is re-run."
    exit 0
  fi
  if ! gh api "repos/$REPO/check-runs/$id/annotations" --jq '.[].message' | grep -q 'not acquired by Runner'; then
    echo "\"$name\" was cancelled before it started, but not for want of a machine. Nothing is re-run."
    exit 0
  fi
  echo "\"$name\" never got a machine."
  STARVED=$((STARVED + 1))
done <<< "$NOT_PASSED"

if [ "$ATTEMPT" -ge "$MOST" ]; then
  echo "That was attempt $ATTEMPT of at most $MOST, so this stops here. Re-run it by hand when GitHub has machines again."
  exit 0
fi

if [ "$DRY" = --dry-run ]; then
  echo "Would re-run $STARVED job(s) of run $RUN (attempt $ATTEMPT of at most $MOST)."
  exit 0
fi
echo "Re-running $STARVED job(s) of run $RUN (attempt $ATTEMPT of at most $MOST)."
gh run rerun "$RUN" --repo "$REPO" --failed
