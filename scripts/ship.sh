#!/usr/bin/env bash
# Usage: scripts/ship.sh            ship the current candidate (its change number, C-n, is the version)
#        scripts/ship.sh rollback   revert the live change and make the previous one live again
set -euo pipefail
cd "$(dirname "$0")/.."
CL=scripts/yo
MAIN="${YO_MAIN:-${CLAUDER_MAIN:-main}}"
# The state this script writes after the tag is committed too, so the tree is clean when it ends.
commit_state() { git add -A work && { git diff --cached --quiet || git commit -q -m "$1"; }; }
if [ "${1:-}" = rollback ]; then
  live=$($CL get live); target=$($CL get rollback-target)
  [ -n "$live" ] || { echo "nothing live"; exit 1; }
  [ -n "$target" ] || { echo "nothing to roll back to"; exit 1; }
  git checkout "$MAIN"
  # Reverse the product files of the live merge only. A plain `git revert -m 1` would also revert the
  # work/ records and SPEC.md, which later commits have changed, and conflict with them.
  patch_file=$(mktemp)
  git diff "$live^1" "$live" -- . ':(exclude)work' ':(exclude)SPEC.md' > "$patch_file"
  [ -s "$patch_file" ] || { echo "nothing to roll back in $live"; exit 1; }
  git apply -R --index "$patch_file"
  git commit -q -m "rollback $live (back to $target)"
  [ -x scripts/deploy.sh ] && scripts/deploy.sh "$target"
  $CL ship-done "$target" --rollback-of "$live"
  commit_state "work: $target live (rolls back $live)"
  exit 0
fi
cand=$($CL get candidate)
[ -n "$cand" ] || { echo "no candidate"; exit 1; }
[ -z "${1:-}" ] || [ "$1" = "$cand" ] || { echo "the candidate is $cand, not $1"; exit 1; }
# A candidate must carry product commits: refuse an empty branch, and uncommitted product files.
[ -z "$(git status --porcelain -- . ':(exclude)work')" ] || { echo "uncommitted product files: commit them on build/$cand first"; exit 1; }
git diff --quiet "$MAIN...build/$cand" -- . ':(exclude)work' ':(exclude)SPEC.md' && { echo "build/$cand has no product commits"; exit 1; }
[ -x scripts/test.sh ] && scripts/test.sh
git checkout "$MAIN"
git merge --no-ff "build/$cand" -m "ship $cand"
git tag "$cand"
[ -x scripts/deploy.sh ] && scripts/deploy.sh "$cand"
$CL ship-done "$cand"
commit_state "work: $cand live"
