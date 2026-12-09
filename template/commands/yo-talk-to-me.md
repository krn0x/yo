---
description: Discuss an idea or change about the spec (discussion only; /yo-propose drafts proposals)
argument-hint: <topic | parked item title | close>
---
/yo-talk-to-me $ARGUMENTS

The hook opened or continued a thread; its name and file are in the `[yo]` context line.

- Discuss freely and read anything needed. Prototype only under `work/talk-to-me/<name>/code/`.
- Keep the thread note small, linking `[[name]]`s you mention.
- Never write a proposal here: the human says `/yo-propose` when it is time. Never edit `SPEC.md`, `src/` or `tests/`. Never build.
- If nothing changes, say so. The thread closes by itself when a change is approved or a build, try or ship starts; the human need not close it.
- Reply: the file pointer plus one line. Then `scripts/yo status`.
