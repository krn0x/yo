---
disable-model-invocation: true
description: Discuss an idea or change about the spec (discussion only; /yo-propose drafts proposals)
argument-hint: <topic | parked item title>
---
/yo $ARGUMENTS

The hook opened or continued a thread; its name and file are in the `[yo]` context line.

- Discuss freely and read anything needed. Prototype only under `.yo/threads/<name>/code/`.
- Do not write notes into the thread file: the hook records your final reply there, with links, at no token cost.
- Never write a proposal here: the human says `/yo-propose` when it is time. Never edit `SPEC.md`, `src/` or `tests/`. Never build.
- A new thread: first rename it to two to four meaningful words with `.yo/scripts/yo name <thread> <new-name>` (only in the turn that opened it).
- Make `Thread: <name>` the first line of every reply, right after the yo mark.
- If nothing changes, say so. The thread closes by itself when a change is approved, a build, try or ship starts, or the human parks it with a bare `/yo-park-it`.
- Reply briefly. The `Thread:` line names the thread; never give a file path.
