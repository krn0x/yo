---
disable-model-invocation: true
description: Reject the live proposal, or with none waiting throw away everything not shipped
argument-hint: [reason]
---
/yo-rejected $ARGUMENTS

**With a proposal waiting,** the hook marks it `rejected` and stores the reason. The thread stays open. The hook has already done this and gives you a `[yo] relay` line: reply with exactly its text, inside the banner, and nothing else. Use no tools.

**With none waiting,** it throws away everything not shipped. When the `[yo]` line says so, ask its question with the AskUserQuestion tool, exactly as given (there are two when `SPEC.md` has uncommitted changes). The hook reads the answer and does all of it itself: never run a git command or edit a file for this. Then do what the hook says: report the result in plain words or, only when it says git cannot revert, name the clashing text and draft the proposal it describes, in this turn. After a closed question, or when the tool is not available, say nothing was changed.

If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
