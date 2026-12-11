---
disable-model-invocation: true
description: Build the approved change or fix a named defect, unattended, on a branch
argument-hint: [fix: defect or parked item title]
---
/yo-build $ARGUMENTS

1. Restate in a few lines what you will build. Run `.yo/scripts/yo branch <C>` (the change number in the `[yo]` line; it needs no number from the human).
2. For `fix:` cite the `SPEC.md` clause the product violates in the Build section of `.yo/changes/<C>.md`. No clause means a spec gap: run `.yo/scripts/yo spec-gap <C>` (it takes the fix out of the queue and ends the build) and say "spec gap: start with /yo".
3. If `SPEC.md` is ambiguous, stop and ask; the answer goes through `/yo`, `/yo-propose` then `/yo-approved`. For other questions the human answers by typing `/yo-build` again with a sentence. If they tell you to stop, run `.yo/scripts/yo stop <C>`.
4. Build and test unattended. The next version is `SPEC.md` now versus `SPEC.md` at the last release tag.
5. Write the Build section of `.yo/changes/<C>.md`: what was built, tests, result, links to the real names (for example `[[C-012]]`, never a placeholder). Never edit `SPEC.md`.
6. Finish: `.yo/scripts/yo build-done <C> pass` (tests green) or `fail`. Never ship.
7. After a pass, say in plain words what the script printed: the build is committed on its own branch, the human's work is not changed yet, and they can read what was built with the `git diff` it names.
