---
disable-model-invocation: true
description: Draft one spec proposal from the open thread, or from the text given
argument-hint: [what you want, or notes]
---
/yo-propose $ARGUMENTS

No `/yo` is needed first. With no open thread, the hook opens one holding the text: rename it as the `[yo]` line says. When the text says what is wanted and leaves no real choice open, draft at once. When it leaves one open, draft nothing and ask about it; the thread stays open for `/yo`, then `/yo-propose` again. Text that leans on earlier talk (`propose that`) is read with the conversation in this session; when you cannot tell what it refers to, ask.

The thread is open; its name is in the `[yo]` context line. When the notes are clearly about something else than the thread, run `.yo/scripts/yo split <thread> <new-name>` first, say in one line which thread was parked, and draft from the new one; "same thread" means run `.yo/scripts/yo join`.

**A stopped build comes first.** When the `[yo]` line says a stopped build is queued, ask its question with the AskUserQuestion tool, exactly as given, before drafting or revising anything. The hook reads the answer and drops the build itself. After a Yes, say which build was dropped, and say so too if `SPEC.md` still holds text that only the dropped change asked for. After a No, a closed question, or when the tool is not available, draft nothing: say the build stays stopped and queued, and that `/yo-build` continues it.

**A build that waits for the human is not a stopped one.** It stays as it is while you draft. When the `[yo]` line names one and this proposal answers its question, add `--answers <C>` (the waiting build) to `yo new` below, and say in the reply that it answers that build and that after `/yo-approved` a bare `/yo-build` goes on with it. When the proposal is about something else, leave it out: it gets its own build.

1. Copy `SPEC.md` into the thread's `code/` as `<thread>-SPEC.txt` (plain text, so it stays out of the graph) and edit the copy. A proposal may contain any number of changes.
2. Run `.yo/scripts/yo new C --from <thread> --title "<intent, one line>"`, then `.yo/scripts/yo diff <C> <edited copy>`. The proposal is a new change, `C-n`.
   `diff` also adds this proposal's `- [[C-n]] <intent>` line to the Approvals list in `SPEC.md`; do not add it yourself.
   If the proposal changes only what `SPEC.md` says and needs no change to the product (a wording fix, a Protect entry), add `--no-build` to `yo new`: approving it marks it done, with nothing to build. If the `[yo]` line says this is the setup proposal, follow it: draft the Build, test and ship section (or a first `SPEC.md`), write `.yo/init-report.md`, and know that `yo diff` marks it `build: none`.
3. A live proposal that is not approved is revised in place: if this is the same idea, edit the copy and run `.yo/scripts/yo revise <C> <edited copy> [--title "<intent>"]` instead of `yo new` (it keeps its number; say "revised C-n"). Use `yo new` only after a rejection, or for a different idea, which withdraws the previous proposal (say so in one line; ask one question when it is unclear). An approved change is never edited.
3b. When the Ship part is touched, check that each outward step it names is either run by the `Deploy (outward)` command or written as the human's own step, and say which is missing.
4. If the human corrected or confirmed a knowledge note's purpose in this thread, edit only its `Purpose:` line in `.yo/known/<name>.md` and set `status: reviewed`.
5. Name the proposal `C-n` in your reply (the hook records the reply in the thread, with the link). Never edit `SPEC.md` itself. Never build.
6. Reply: open with the thread header the `[yo]` line gives, then name `.yo/scripts/yo show-proposal` first, as the way to read the whole proposed spec, and only then a one-line summary of what it changes (and that it has nothing to build, if so). After the summary, list in a few short lines what the proposal decides that the human never discussed; when there is nothing of the kind, add nothing. Say this in every reply that drafts or revises a proposal: the human need not read the proposal to learn of it. Then, on a line of its own, what comes next: the human types `/yo-approved` to take the proposal, `/yo-rejected` to drop it, or `/yo-propose` again with notes to change it. Say this in every reply of this command, a revised proposal included. Never point to the change file or its diff, and never give a file path.
