---
disable-model-invocation: true
description: Turn Yo off and work as regular Claude Code; asks first when something is going on, `now` does not
argument-hint: [now]
---
/yo-exit $ARGUMENTS

The hook turns Yo off. While off, messages need no command and nothing is enforced; `/yo` turns it back on.

When a command is unfinished or a declared run is going, the `[yo]` line gives a question: ask it with the AskUserQuestion tool, exactly as given and with no answer filled in. The hook reads the choice and carries it out itself. When Yo is off after it, say what the hook says as plain text, with no banner. When the human goes back or closes the question, Yo stays on and nothing was changed: say so, and that `/yo-exit now` turns it off without a menu.

Otherwise the hook has already done it. A `[yo] relay` line means: reply with exactly its text (plain text, no banner: Yo is off now), and nothing else. Use no tools. If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
