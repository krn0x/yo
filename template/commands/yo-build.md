---
disable-model-invocation: true
description: Build the approved change or fix a named defect, unattended, on a branch
argument-hint: [fix: defect or parked item title]
---
/yo-build $ARGUMENTS

1. Restate in a few lines what you will build. Run `.yo/scripts/yo branch <C>` (the change number in the `[yo]` line; it needs no number from the human). It makes the build's own folder, beside the project in `<project>-yo-trees/build/<C>`, from the main branch as committed, or finds the one an earlier try left, and prints it with the build's outputs folder `<project>-yo-out/build-<C>`. Make every product change in that folder and run the build and tests there (files git ignores, such as installed dependencies, are not in it: set up what you need; the links Yo made for the project's `inputs` and `outputs` are never part of the build; write results to the outputs, never to an input). Never change the human's own folder or branch. Run `.yo/scripts/yo` from the project folder.
2. For `fix:` cite the `SPEC.md` clause the product violates in the Build section of `.yo/changes/<C>.md`. No clause means a spec gap: run `.yo/scripts/yo spec-gap <C>` (it takes the fix out of the queue and ends the build) and say "spec gap: start with /yo".
3. If `SPEC.md` is ambiguous, stop and ask; the answer goes through `/yo`, `/yo-propose` then `/yo-approved`. For other questions the human answers by typing `/yo-build` again with a sentence, which is accepted whenever the build is unfinished: it answers, redirects or stops this build. If they tell you to stop, run `.yo/scripts/yo stop <C>`.
4. Build and test unattended. The next version is `SPEC.md` now versus `SPEC.md` at the last release tag.
5. Write the Build section of `.yo/changes/<C>.md`: what was built, tests, result, links to the real names (for example `[[C-012]]`, never a placeholder). Never edit `SPEC.md`.
6. Finish: `.yo/scripts/yo build-done <C> pass` (tests green) or `fail`. Never ship. When the build changes a file the Build, test and ship section was learned from, `pass` first asks: read its Build, Test and Ship lines against the changed files, then add `--setup fits` (the ship records the new hashes) or `--setup wrong "<what is wrong>"` (nothing is recorded; say what is wrong and to say `/yo-propose`). A change the build made to Yo's block in `CLAUDE.md` is put back before the commit: say so when the script does.
7. After a pass, say in plain words what the script printed: the build is committed on its own branch, the human's work is not changed yet, and give them the build's folder as a full path, how to try it by hand before shipping (`cd` to it, then the run or test command of the Build, test and ship section), where its outputs go, and the `git diff` it names to read what was built.
