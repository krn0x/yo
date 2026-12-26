---
disable-model-invocation: true
description: Ship the tested candidate (its change number is the version), or roll back
argument-hint: [anything you want to say]
---
/yo-ship $ARGUMENTS

0. A main branch with new commits since the build was made is no refusal: the `[yo]` line says so and what to run. Merge it in the build's own folder, resolve a clash there (ask the human when it is a matter of choice), and ship; the script runs the tests again. Say in one line that it had moved, by its real name. When a step of the ship is wrong (a Ship line that no longer fits), stop and say so: the human corrects it with `/yo-propose` and `/yo-approved`, and `/yo-ship` goes on with the corrected step.
0b. Read the human's sentence, if any, and do what it says (ship, go on, change course, roll back, or stop); while a ship is unfinished a sentence is always accepted and acts on that ship. A bare `/yo-ship` ships the candidate. A rollback or anything unclear is confirmed first: say what you understood and stop. To stop, run `.yo/scripts/yo stop <C>`. When the `[yo]` line says a ship is half done, say so and finish it, or, on a sentence asking to undo it, confirm first and then run `.yo/scripts/ship.sh undo` (only while nothing has left the machine). The script is safe to run again.
1. State what ships: the spec delta since the last ship, linking the real change (for example `[[C-012]]`, never a placeholder).
   In the Yo repo only, name the version this ship gets (the `[yo]` line says it) before shipping; when the sentence names one (`/yo-ship 1.0`), run `.yo/scripts/ship.sh 1.0`.
2. Run the script from the `[yo]` context line (`.yo/scripts/ship.sh`, or `.yo/scripts/ship.sh rollback`); steps are in `.yo/RUNBOOK.md`. Yo's own state is kept out of git, so the script commits none. If it fails, stop and report; do not hand-edit state. Run it as background work you start where the human sees it start; a plain `/yo` typed meanwhile is answered in its own turn and never slows, blocks or pauses it.
3. Write the Ship section of the change file named in the `[yo]` line (`.yo/changes/<C>.md`): what shipped, spec delta, documents produced, rollback notes.
4. Say in plain words that the change is now part of the human's work (or, after a rollback, what went back). A rollback of the first change shipped has no earlier version: say so, and offer `.yo/scripts/ship.sh undo-first` (it takes main back before the ship and removes its tag); run it only after the human confirms.
4a. When the script says nothing was sent off this machine, or that a rollback kept a file the Deploy line runs, say so in your reply. You may write the record until this turn ends.
4b. The ship and its cleanup are separate: the change is shipped even when cleanup kept the build's folder. If the script says what was kept and why, tell the human in plain words; `.yo/scripts/ship.sh tidy <C>` runs the cleanup again, safely, and also when the human asks for it in words after `/yo-ship`.
5. If the script printed a `/clear now saves …` line, end your reply with that line, word for word.
