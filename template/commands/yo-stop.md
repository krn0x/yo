---
disable-model-invocation: true
description: End whatever Yo command is running or waiting; a way out in every state (answered by the hook)
---
/yo-stop

The hook ends the command itself: it undoes nothing, and says what was left and what to type next. The hook has already done this and gives you a `[yo] relay` line: reply with exactly its text, inside the banner, and nothing else. Use no tools. If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
