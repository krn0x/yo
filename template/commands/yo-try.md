---
description: Throwaway experiment in its own worktree, with a budget and kill criterion
argument-hint: <idea or parked item title>
---
/yo-try $ARGUMENTS

1. Fill in the Question, Budget and Kill criterion sections of `work/try/<name>/<name>.md` before doing anything.
2. Work only in a git worktree at `work/try/<name>/tree` (`git worktree add`). Stop at the budget.
3. If you need the human (a login, a manual check), ask and stop; they reply with `/yo-try reply: ...`.
4. Write `work/try/<name>/<name>-result.md`: what was learned. Link items by their real names (for example `[[2026-12-09-cache]]` or `[[C-012]]`), never a placeholder. Experiment code is never merged. Adoption goes `/yo-talk-to-me`, `/yo-propose`, `/yo-approved`, `/yo-build`.
5. Finish: `scripts/yo finish <name>`. Report with the file pointer and one line.
