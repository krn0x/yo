---
disable-model-invocation: true
description: Turn Yo off and work as regular Claude Code (done by the hook)
---
/yo-exit

The hook turns Yo off. While off, messages need no command and nothing is enforced; `/yo` turns it back on. The hook has already done this and gives you a `[yo] relay` line: reply with exactly its text (plain text, no banner: Yo is off now), and nothing else. Use no tools. If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
