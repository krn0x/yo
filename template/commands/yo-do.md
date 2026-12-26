---
disable-model-invocation: true
description: Do a one-off job outside this project (install, set up a folder, run something); never touches this project
argument-hint: <what to do>
---
/yo-do $ARGUMENTS

The hook accepted an ad-hoc job; the scratch folder is in the `[yo]` context line.

1. First write the exact actions as a short list, each with the place it writes (a folder, a remote). Then do those and nothing more, in this turn: typing `/yo-do` was the yes. Run it as background work you start where the human sees it start; a plain `/yo` typed meanwhile is answered in its own turn and never slows, blocks or pauses it.
2. Anything that turns up beyond the list: report it and stop; it needs another `/yo-do`.
3. Scratch work goes in the temp folder the `[yo]` line names. Any other place must be in your list.
4. Never write to this project, its `.git` included: pushing it is part of a ship, which `/yo-ship` runs, and changing it goes through `/yo-propose`. Never touch a protected path. Never edit `SPEC.md`, the product or Yo's records. A build or ship may be going beside this job: leave it alone.
4b. When a long run goes on after this turn, declare it before the turn ends, `.yo/scripts/yo background "<label>" "<what it is>" <process id>`, and say so in your reply. The job stays open until it ends; then say its result and run `.yo/scripts/yo background-done`.
5. Reply briefly: what was made or changed, where, and anything left undone. The hook keeps your reply, the files written and the commands run in the job's note.
