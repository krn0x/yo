---
description: Release the tested candidate under a named version, or roll back
argument-hint: <V-n | rollback>
---
/ship-it $ARGUMENTS

1. State what ships: the spec delta since the last release, linking `[[B-n]]` and `[[P-n]]`.
2. Run the script from the `[clauder]` context line (`scripts/ship.sh <V>`); steps are in `RUNBOOK.md`. If it fails, stop and report; do not hand-edit state.
3. Write `work/ship/<V>.md`: what shipped, spec delta, documents produced, rollback notes.
