---
disable-model-invocation: true
description: Park an idea or defect verbatim, or with no text park and close the open thread (done by the hook)
argument-hint: [spec|try|defect: <text>] (empty: park the thread)
---
/yo-park-it $ARGUMENTS

The hook stores this text verbatim in `.yo/park/` (with no text it parks the open thread and closes it). The hook has already done this and gives you a `[yo] relay` line: reply with exactly its text, inside the banner, and nothing else. Use no tools. If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
