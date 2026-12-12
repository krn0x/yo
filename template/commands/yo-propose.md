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
   If the proposal changes only what `SPEC.md` says and needs no change to the product (a wording fix, a Protect entry), add `--no-build` to `yo new`: approving it marks it done, with nothing to build. If the `[yo]` line says this is the setup proposal, follow it: draft the Build, test and ship section (or a first `SPEC.md`), write `.yo/init-report.md`, and know that `yo diff` marks it `build: none`.
3. A new proposal withdraws the previous one. Edit the proposal file only to refine the intent line.
4. If the human corrected or confirmed a knowledge note's purpose in this thread, edit only its `Purpose:` line in `.yo/known/<name>.md` and set `status: reviewed`.
5. Name the proposal `C-n` in your reply (the hook records the reply in the thread, with the link). Never edit `SPEC.md` itself. Never build.
6. Reply: start with the line `Thread: <name>`, then name `.yo/scripts/yo show-proposal` first, as the way to read the whole proposed spec, and only then a one-line summary of what it changes (and that it has nothing to build, if so). Never point to the change file or its diff, and never give a file path.
