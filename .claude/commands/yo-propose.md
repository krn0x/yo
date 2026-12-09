---
description: Draft one spec proposal from the open thread
argument-hint: [notes]
---
/yo-propose $ARGUMENTS

The hook confirmed an open thread; its ID is in the `[yo]` context line.

1. Copy `SPEC.md` into the thread's `code/` as `<T>-SPEC.md` and edit the copy. A proposal may contain any number of changes.
2. Run `scripts/yo new P --from <T> --title "<intent, one line>"`, then `scripts/yo diff <P> <edited copy>`.
   `diff` also adds this proposal's `- [[P-n]] <intent>` line to the Approvals list in `SPEC.md`; do not add it yourself.
3. A new proposal withdraws the previous one. Edit the proposal file only to refine the intent line.
4. Record the proposal in the thread note with its `[[P-n]]` link. Never edit `SPEC.md` itself. Never build.
5. Reply: the file pointer plus one line. Then `scripts/yo status`.
