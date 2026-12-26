---
disable-model-invocation: true
description: Stop what is running or waiting, chosen from a menu; `now` stops everything at once
argument-hint: [what] or now
---
/yo-stop $ARGUMENTS

The hook works out what is running, waiting or open, and stops what the human picks. When the `[yo]` line gives a question, ask it with the AskUserQuestion tool, exactly as given and with no answer filled in. The hook reads the choice and carries it out: never stop a command, a build or a declared run yourself. Then say in plain words what was stopped, what was left as it was and what to type next.

Two things are yours, and only when the hook says so: stopping background work that was never declared (with the TaskStop tool; then check that it has ended, and say so), and writing the result note of an experiment the human ended.

When the question is closed, or the tool is not available, nothing was stopped: say so, and that `/yo-stop now` stops everything without a menu. An answer typed instead of picked changes nothing either: read it and answer it.

With `now`, or with nothing to stop, the hook has already done it. A `[yo] relay` line means: reply with exactly its text, inside the banner, and nothing else. If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
