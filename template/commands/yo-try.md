---
disable-model-invocation: true
description: Experiment in its own worktree, open until you end it; every /yo-try continues the open one
argument-hint: <what to try, what to do next, or that it is done>
---
/yo-try $ARGUMENTS

1. If an experiment is open (the `[yo]` line says so), this message continues it, whatever it says. If it plainly asks for something unrelated, ask whether to end the open one first, and do nothing else.
2. If none is open, read the message: resume a past experiment it continues (`.yo/scripts/yo try-resume <name>`), or start a new one with a meaningful name of two to four words you choose (`.yo/scripts/yo try-new <name> "<title>"`). The human never names an experiment.
3. A new one: fill in Question, Budget and Kill criterion in `.yo/try/<name>/<name>.md`, then make the git worktree `.yo/try/<name>/tree` and work only there. Never remove the worktree or anything in the experiment folder: experiments are kept.
4. Write `.yo/try/<name>/<name>-result.md` with these sections: Outcome (one line), What was done, Where things are, How to continue or re-run, Cost and credentials needed (names only, never values), Key numbers. A resumed one appends under a dated heading. Link items by their real names. Experiment code is never merged; adoption goes `/yo`, `/yo-propose`, `/yo-approved`, `/yo-build`.
5. Never end the experiment yourself: it stays open across messages and sessions. At the budget or kill criterion, say so and ask. When the human says it is over: `.yo/scripts/yo finish <name> --outcome "<one line>"` (done) or `.yo/scripts/yo stop <name> --reason "<why>"` (stopped), then repeat back the outcome line.
6. Reply briefly, naming the experiment; never give a file path.
