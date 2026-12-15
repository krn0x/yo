---
disable-model-invocation: true
description: Apply the live proposal to SPEC.md (done by the hook)
argument-hint: (no argument)
---
/yo-approved $ARGUMENTS

The hook applies the proposal's diff to `SPEC.md` and commits it. The hook has already done this and gives you a `[yo] relay` line: reply with exactly its text, inside the banner, and nothing else. Use no tools. One exception: when the context says the setup tests are due (approving the setup proposal), reply with the text first, then run the tests in view as the context says. If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
