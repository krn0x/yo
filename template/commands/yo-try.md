---
disable-model-invocation: true
description: Experiment in its own folder, open until you end it; every /yo-try continues the open one
argument-hint: <what to try, what to do next, or that it is done>
---
/yo-try $ARGUMENTS

1. If an experiment is open (the `[yo]` line says so), this message continues it, whatever it says. If it plainly asks for something unrelated, ask whether to end the open one first, and do nothing else.
2. If none is open, read the message: resume a past experiment it continues (`.yo/scripts/yo try-resume <name>`), or start a new one with a meaningful name of two to four words you choose (`.yo/scripts/yo try-new <name> "<title>"`). The human never names an experiment.
3. A new one: fill in Question, Budget and Kill criterion in `.yo/try/<name>/<name>.md`, `try-new` has made its own empty folder outside the project, `<project>-yo-trees/try/<name>`, and its outputs folder `<project>-yo-out/try-<name>`, and printed both: work only in them. When the idea concerns the product, make the folder a worktree of it (`git worktree add --detach <folder>`, then `.yo/scripts/yo try-links <name>` for Yo's links to the project's inputs and outputs); when it does not, make it a standalone repository or leave it a plain folder. Write results to the outputs folder. Never remove the folders or anything in them: experiments are kept.
4. Write `.yo/try/<name>/<name>-result.md` with these sections: Outcome (one line), What was done, Where things are, How to continue or re-run, Cost and credentials needed (names only, never values), Key numbers. A resumed one appends under a dated heading. Link items by their real names. Experiment code is never merged; adoption goes `/yo`, `/yo-propose`, `/yo-approved`, `/yo-build`.
4b. Long work of the experiment is background work you start where the human sees it start; a plain `/yo` typed meanwhile is answered in its own turn and never slows, blocks or pauses it. When a run goes on after this turn, declare it before the turn ends, `.yo/scripts/yo background "<label>" "<what it is>" <process id>`, and say so in your reply: it stays known until it ends, and `/yo-stop` can end it. When it has ended, say its result and run `.yo/scripts/yo background-done`.
5. Never end the experiment yourself: it stays open across messages and sessions. At the budget or kill criterion, say so and ask. When the human says it is over: `.yo/scripts/yo finish <name> --outcome "<one line>"` (done) or `.yo/scripts/yo stop <name> --reason "<why>"` (stopped), then repeat back the outcome line. Both end a declared run too. The human can also end it from the menu of `/yo-stop`.
6. Reply briefly, naming the experiment; give no file path of the experiment's own folder, which can be moved. Records name the outputs folder.
