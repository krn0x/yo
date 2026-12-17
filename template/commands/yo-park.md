---
disable-model-invocation: true
description: Park an idea or defect verbatim (done by the hook)
argument-hint: [spec|try|defect:] <text>
---
/yo-park $ARGUMENTS

The hook stores this text verbatim in `.yo/park/`. A bare `/yo-park` is refused: a thread closes by itself and a change of topic parks the old thread. The hook has already done this and gives you a `[yo]` relay line: reply with exactly its text, inside the banner, and nothing else. Use no tools. If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
