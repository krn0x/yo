#!/usr/bin/env bash
# Usage: .yo/scripts/ship.sh            ship the current candidate (its change number, C-n, is the version)
#        .yo/scripts/ship.sh rollback   revert the live change and make the previous one live again
set -euo pipefail
cd "$(dirname "$0")/../.."
CL=.yo/scripts/yo
# test.sh and deploy.sh come from the Build and release section of SPEC.md and live in .yo/scripts/;
# a project that already had its own in scripts/ keeps them there.
run_step() { for d in .yo/scripts scripts; do [ -x "$d/$1.sh" ] && { "$d/$1.sh" "${@:2}"; return; }; done; return 0; }
MAIN="${YO_MAIN:-${CLAUDER_MAIN:-main}}"
# Yo's own state (.yo/) is never committed: it is kept out of git, so the tree is clean when this ends.
commit_state() { :; }
if [ "${1:-}" = rollback ]; then
  live=$($CL get live); target=$($CL get rollback-target)
  [ -n "$live" ] || { echo "nothing live"; exit 1; }
  [ -n "$target" ] || { echo "nothing to roll back to"; exit 1; }
  git checkout "$MAIN"
  # Reverse the product files of the live merge only. A plain `git revert -m 1` would also revert the
  # .yo/ records and SPEC.md, which later commits have changed, and conflict with them.
  patch_file=$(mktemp)
  git diff "$live^1" "$live" -- . ':(exclude).yo' ':(exclude)SPEC.md' > "$patch_file"
  [ -s "$patch_file" ] || { echo "nothing to roll back in $live"; exit 1; }
  git apply -R --index "$patch_file"
  git commit -q -m "rollback $live (back to $target)"
  $CL restore >/dev/null   # git may have removed Yo's command files
  run_step deploy "$target"
  $CL ship-done "$target" --rollback-of "$live"
  commit_state "work: $target live (rolls back $live)"
  exit 0
fi
cand=$($CL get candidate)
[ -n "$cand" ] || { echo "no candidate"; exit 1; }
[ -z "${1:-}" ] || [ "$1" = "$cand" ] || { echo "the candidate is $cand, not $1"; exit 1; }
# A candidate must carry product commits: refuse an empty branch, and uncommitted product files.
[ -z "$(git status --porcelain -- . ':(exclude).yo')" ] || { echo "uncommitted product files: commit them on build/$cand first"; exit 1; }
git diff --quiet "$MAIN...build/$cand" -- . ':(exclude).yo' ':(exclude)SPEC.md' && { echo "build/$cand has no product commits"; exit 1; }
run_step test
git checkout "$MAIN"
git merge --no-ff "build/$cand" -m "ship $cand"
git tag "$cand"
$CL restore >/dev/null   # a merge that untracks Yo files deletes them from disk
run_step deploy "$cand"
$CL ship-done "$cand"
commit_state "work: $cand live"
