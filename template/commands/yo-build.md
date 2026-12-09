---
description: Build the approved change or fix a named defect, unattended, on a branch
argument-hint: [fix: defect or parked item title]
---
/yo-build $ARGUMENTS

1. Restate in a few lines what you will build. Run `scripts/yo branch <C>` (the change number in the `[yo]` line; it needs no number from the human).
2. For `fix:` cite the `SPEC.md` clause the product violates in the Build section of `work/changes/<C>.md`. No clause means a spec gap: stop and say "use /yo-talk-to-me".
3. If `SPEC.md` is ambiguous, stop and ask; the answer goes through `/yo-talk-to-me`, `/yo-propose` then `/yo-approved`. The human can answer `/yo-build reply: ...` only for non-spec matters.
4. Build and test unattended. The next version is `SPEC.md` now versus `SPEC.md` at the last release tag.
5. Write the Build section of `work/changes/<C>.md`: what was built, tests, result, links to the real names (for example `[[C-012]]`, never a placeholder). Never edit `SPEC.md`.
6. Finish: `scripts/yo build-done <C> pass` (tests green) or `fail`. Never ship.
