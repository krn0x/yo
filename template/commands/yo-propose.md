---
disable-model-invocation: true
description: Draft one spec proposal from the open thread
argument-hint: [notes]
---
/yo-propose $ARGUMENTS

The hook confirmed an open thread; its name is in the `[yo]` context line.

1. Copy `SPEC.md` into the thread's `code/` as `<thread>-SPEC.txt` (plain text, so it stays out of the graph) and edit the copy. A proposal may contain any number of changes.
2. Run `.yo/scripts/yo new C --from <thread> --title "<intent, one line>"`, then `.yo/scripts/yo diff <C> <edited copy>`. The proposal is a new change, `C-n`.
   `diff` also adds this proposal's `- [[C-n]] <intent>` line to the Approvals list in `SPEC.md`; do not add it yourself.
3. A new proposal withdraws the previous one. Edit the proposal file only to refine the intent line.
4. If the human corrected or confirmed a seeded note's purpose in this thread, edit only its `Purpose:` line in `.yo/known/<name>.md` and set `status: reviewed`.
5. Name the proposal `C-n` in your reply (the hook records the reply in the thread, with the link). Never edit `SPEC.md` itself. Never build.
6. Reply: start with the line `Thread: <name>`, then name the proposal and say in a line or two what it changes. Never give a file path.
