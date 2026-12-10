---
disable-model-invocation: true
description: Reject the live proposal, with an optional reason (done by the hook)
argument-hint: [reason]
---
/yo-rejected $ARGUMENTS

The hook marks the live proposal `rejected` and stores the reason. The thread stays open. The hook has already done this and gives you a `[yo] relay` line: reply with exactly its text, inside the banner, and nothing else. Use no tools. If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
