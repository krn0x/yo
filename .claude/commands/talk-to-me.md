---
description: Discuss an idea or change; may end in one spec proposal
argument-hint: <topic | K-n | Q-n | close>
---
/talk-to-me $ARGUMENTS

The hook opened or continued a thread; its ID and file are in the `[clauder]` context line.

- Discuss freely and read anything needed. Prototype only under `work/talk-to-me/<T>/code/`.
- Keep the thread note small, linking `[[ID]]`s you mention.
- To propose a spec change: copy `SPEC.md` into the thread's `code/` as `<T>-SPEC.md`, edit the copy, then run
  `scripts/clauder new P --from <T> --title "<intent, one line>"` and `scripts/clauder diff <P> <edited copy>`.
  `diff` also adds this proposal's `- [[P-n]] <intent>` line to the Approvals list in `SPEC.md`; do not add it yourself.
  A new proposal withdraws the previous one. Edit the proposal file only to refine the intent line.
- Never edit `SPEC.md`, `src/` or `tests/`. Never build.
- If nothing changes, say so. The human closes the thread with `/talk-to-me close`.
- Reply: the file pointer plus one line. Then `scripts/clauder status`.
