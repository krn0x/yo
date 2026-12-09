---
description: Build an approved spec delta or fix a named defect, unattended, on a branch
argument-hint: <P-n | fix: defect or K-n>
---
/yo-build $ARGUMENTS

1. Restate in a few lines what you will build. Run `scripts/yo branch <B>`.
2. For `fix:` cite the `SPEC.md` clause the product violates in `work/build/<B>.md`. No clause means a spec gap: stop and say "use /yo-talk-to-me".
3. If `SPEC.md` is ambiguous, stop and ask; the answer goes through `/yo-talk-to-me`, `/yo-propose` then `/yo-approved`. The human can answer `/yo-build reply: ...` only for non-spec matters.
4. Build and test unattended. The next version is `SPEC.md` now versus `SPEC.md` at the last release tag.
5. Write `work/build/<B>.md`: what was built, tests, result, links to the real IDs (for example `[[P-004]]`, never a placeholder). Never edit `SPEC.md`.
6. Finish: `scripts/yo build-done <B> pass` (tests green) or `fail`. Never ship.
