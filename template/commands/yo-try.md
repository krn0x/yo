---
disable-model-invocation: true
description: Experiment in its own worktree, kept and continuable (/yo-try <name> continues one), with a budget and kill criterion
argument-hint: <idea | parked item | experiment name to continue>
---
/yo-try $ARGUMENTS

1. A new experiment: first, before making the worktree, give it a meaningful name of two to four words with `.yo/scripts/yo name <name> <new-name>`. A continued one (`/yo-try <experiment name>`) keeps its name, folder and worktree: read its files first.
2. Fill in the Question, Budget and Kill criterion sections of `.yo/try/<name>/<name>.md` before doing anything else.
3. Work only in the git worktree at `.yo/try/<name>/tree` (`git worktree add` for a new one). Stop at the budget. Never remove the worktree or anything in the experiment folder: experiments are kept.
4. If you need the human (a login, a manual check), ask and stop; they answer by typing `/yo-try` again with a sentence. If they tell you to stop, run `.yo/scripts/yo stop <name> --reason "<why>"`.
5. Write `.yo/try/<name>/<name>-result.md` with these sections: Outcome (one line), What was done, Where things are, How to continue or re-run, Cost and credentials needed (names only, never values), Key numbers. A continued experiment appends under a dated heading. Link items by their real names (for example `[[C-012]]`), never a placeholder. Experiment code is never merged. Adoption goes `/yo`, `/yo-propose`, `/yo-approved`, `/yo-build`.
6. Finish: `.yo/scripts/yo finish <name> --outcome "<one line>"`. Report with the file pointer and one line.
