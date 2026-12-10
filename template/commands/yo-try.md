---
disable-model-invocation: true
description: Throwaway experiment in its own worktree, with a budget and kill criterion
argument-hint: <idea or parked item title>
---
/yo-try $ARGUMENTS

1. Fill in the Question, Budget and Kill criterion sections of `.yo/try/<name>/<name>.md` before doing anything.
2. Work only in a git worktree at `.yo/try/<name>/tree` (`git worktree add`). Stop at the budget.
3. If you need the human (a login, a manual check), ask and stop; they answer by typing `/yo-try` again with a sentence. If they tell you to stop, run `.yo/scripts/yo stop <name>`.
4. Write `.yo/try/<name>/<name>-result.md`: what was learned. Link items by their real names (for example `[[cache]]` or `[[C-012]]`), never a placeholder. Experiment code is never merged. Adoption goes `/yo`, `/yo-propose`, `/yo-approved`, `/yo-build`.
5. Finish: `.yo/scripts/yo finish <name>`. Report with the file pointer and one line.
