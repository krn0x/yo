---
description: Release the tested candidate (its change number is the version), or roll back
argument-hint: [anything you want to say]
---
/yo-ship $ARGUMENTS

0. Read the human's sentence, if any, and do what it says (ship, go on, change course, roll back, or stop). A bare `/yo-ship` ships the candidate. A rollback or anything unclear is confirmed first: say what you understood and stop. To stop, run `yo-work/scripts/yo stop <C>`.
1. State what ships: the spec delta since the last release, linking the real change (for example `[[C-012]]`, never a placeholder).
2. Run the script from the `[yo]` context line (`yo-work/scripts/ship.sh`, or `yo-work/scripts/ship.sh rollback`); steps are in `yo-work/RUNBOOK.md`. The script commits the state it writes, so the tree is clean at the end. If it fails, stop and report; do not hand-edit state.
3. Write the Ship section of the change file named in the `[yo]` line (`yo-work/changes/<C>.md`): what shipped, spec delta, documents produced, rollback notes.
