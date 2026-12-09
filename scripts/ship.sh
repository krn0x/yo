#!/usr/bin/env bash
# Usage: scripts/ship.sh V-016            ship the current candidate
#        scripts/ship.sh rollback V-017   revert the live version (V-017 is the new rollback record)
set -euo pipefail
cd "$(dirname "$0")/.."
CL=scripts/clauder
MAIN="${CLAUDER_MAIN:-main}"
if [ "$1" = rollback ]; then
  vid="$2"; live=$($CL get live)
  [ -n "$live" ] || { echo "nothing live"; exit 1; }
  git checkout "$MAIN"
  git revert -m 1 --no-edit "$live"
  [ -x scripts/deploy.sh ] && scripts/deploy.sh "$vid"
  $CL ship-done "$vid" --rollback-of "$live"
  exit 0
fi
vid="$1"; cand=$($CL get candidate)
[ -n "$cand" ] || { echo "no candidate"; exit 1; }
[ -x scripts/test.sh ] && scripts/test.sh
git checkout "$MAIN"
git merge --no-ff "build/$cand" -m "ship $vid ($cand)"
git tag "$vid"
[ -x scripts/deploy.sh ] && scripts/deploy.sh "$vid"
$CL ship-done "$vid"
