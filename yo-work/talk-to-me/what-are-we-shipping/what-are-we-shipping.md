---
id: what-are-we-shipping
type: thread
status: closed
date: 2026-12-09
title: what are we shipping
outcome: "spec changed [[C-027]]"
---
# what are we shipping

## Human
> what are we shipping

## Claude
The candidate is [[C-026]]: build, try and ship are refused outside the Yo repo; other projects get the spec side only. Branch `build/C-026`, 46 tests pass. `/yo-ship` merges it and tags C-026 as the live version (replacing [[C-025]]).
Known leftover: `yo init` still creates an empty `work/try/` in other projects.

## Human
> so describe what yo will do for other repos here

## Human
describe what yo will do for other repos

## Claude
In another repo, after `yo init`, Yo is a spec-keeping system ([[C-026]]):
- `/yo` discusses; threads are files in `work/talk-to-me/`.
- `/yo-propose` drafts a diff against that repo's `SPEC.md`; `/yo-rejected` drops it; `/yo-approved` applies it and commits.
- `/yo-park-it` parks ideas; `/yo-status` shows state; `/yo-exit` and `/yo-enter` switch Yo off and on.
- Hooks require every message to start with a command and limit writes per command; `SPEC.md` changes only through approval.
- Every change is a numbered file (`C-n`) linked to its thread, with `INDEX.txt` as the overview.
It will not build, experiment or release: those commands are refused. Making the code match the spec is up to you or a plain Claude session. Approved changes are not queued, and nothing marks them as built.

## Human
> and how would someonein that repo build and ship

## Human
how would someone in that repo build and ship

## Claude
Outside Yo, the way that repo always did. Today Yo gives them no help:
- Build: `/yo-exit`, then ask Claude (or code by hand) to make the product match `SPEC.md`; `/yo-enter` reports that `SPEC.md` is unchanged. Or just use a Claude session in a repo where Yo hooks don't block writes, since the hooks only gate Yo commands while on.
- Ship: their normal release process (tag, CI, deploy).
Gap: Yo can't tell what the spec asks that the code lacks, since there is no queue or built/live record. A later small step could be a spec-vs-code check, still without owning build or ship. Not in [[C-026]].

## Human
> so i should be able to yo-exit here also and build, if i want?

## Human
so i should be able to yo-exit here also and build, if i want?

## Claude
Yes, in any repo including this one. `/yo-exit` suspends the rules ([[SPEC]] section 6): messages pass unchanged, no write is blocked, only `state.json`, `.claude/` and `scripts/yo` stay protected. `/yo-enter` reports if `SPEC.md` changed meanwhile.
Difference here: Yo's own `/yo-build` and `/yo-ship` record the work (branch, build record, tag). Building while off leaves no record, and `SPEC.md` edits made off must go back through `/yo`.

## Human
> can i test it by yo-exiting and then coming back here and asking you to log it with a plain yo?

## Human
can i test it by yo-exiting, then coming back here and asking you to log it with a plain /yo?

## Claude
You can, but `/yo` can't log it: it may write only this thread folder, and not the change record, build record or tag. What it can do is record in the thread what happened while off, and I can read `git log` to describe it. `/yo-enter` already reports a `SPEC.md` change made while off.
Better test: the other-repo flow itself. Run `yo init` into a scratch repo, try `/yo-build` there (expect the refusal from [[C-026]]), then `/yo-exit`, build by hand, `/yo-enter`. That checks the claim directly.

## Human
> i'm not sure if we should ship this. tell me how yo currently handles build and ship.

## Human
i'm not sure we should ship this. how does yo currently handle build and ship?

## Claude
Today ([[SPEC]] section 6, [[RUNBOOK]]):
- Build: `/yo-build` takes the oldest approved change (or `fix: <defect>`), makes branch `build/C-n`, builds and tests unattended, writes the Build section of `C-n.md`, then `build-done pass|fail`. A pass makes it the candidate; a newer build replaces it.
- Ship: `/yo-ship` states the spec delta, then `scripts/ship.sh`: refuses uncommitted or empty product work, runs `scripts/test.sh` if present, merges `build/C-n` into main, tags `C-n`, runs `scripts/deploy.sh` if present, records live, commits state. `/yo-ship rollback` reverses the live merge's product files.
- Every project gets the same commands, so nothing yet stops them in other repos: that is what [[C-026]] adds, and it has not shipped.
On "should we ship": C-026 only narrows behaviour and is reversible by a later change. The one open doubt is the empty `work/try/` and that other repos lose a build record. If unsure, hold the candidate; nothing else depends on it.

## Human
> explain it better

## Human
explain it better

## Claude
Plain version, in order:
1. You approve a spec change. It waits in a queue.
2. `/yo-build`: Claude works on a side branch (`build/C-026`), writes the code, runs the tests, and writes what it did in the change file. Nothing touches main. If tests pass, that branch becomes "the candidate".
3. `/yo-ship`: Claude says what will go out, then a script merges the branch into main, tags it `C-026` (the tag is the version), and records it as live. Rollback undoes that merge's code.
So build = make it on a branch; ship = put it on main and call it a version.

What [[C-026]] changes: this only happens in the Yo repo. In any other project Yo refuses `/yo-build`, `/yo-try` and `/yo-ship`, and keeps only the spec side.
Why you might hold: the candidate is ready but nothing forces you to ship it. Today other repos could build and ship through Yo; after C-026 they can't. Say `/yo-ship` if you want that, or leave it.

## Human
> i mean - in another repo, how does yo know how to build or ship? assume that repo initially doesn't know about yo, beefore a yo init.

## Human
in another repo, how does yo know how to build or ship? Assume the repo doesn't know about yo before `yo init`.

## Claude
It doesn't know, and today nothing asks.
- Build: `/yo-build` is just an instruction to Claude ("build and test unattended"). Claude has to work out the repo's build and test commands from its files (package.json, Makefile, pyproject, CI config). No place records them, and a wrong guess is possible.
- Ship: `yo init` copies a generic `scripts/ship.sh` (from `template/scripts/`). It only does git: merge `build/C-n`, tag, record. Tests run only if the repo has `scripts/test.sh`, deploy only if it has `scripts/deploy.sh`. A fresh repo has neither, so "ship" means merge and tag with no test and no deploy.
So the repo's real build, test and release steps live in no Yo file. This is the gap behind [[C-026]]: it avoids the problem by not building elsewhere. The alternative would be `yo init` asking for or detecting the build, test and deploy commands once and saving them in `RUNBOOK.md` and `scripts/test.sh`/`deploy.sh`.

## Human
> so where are we

## Human
so where are we

## Claude
- Live: [[C-025]]. Candidate: [[C-026]] (built on `build/C-026`, 46 tests pass), not shipped.
- C-026 limits build, try and ship to the Yo repo; other repos get the spec side only.
- Open doubt (you raised it): in other repos Yo can't know how to build or ship, and C-026 sidesteps that rather than solving it. Choices: ship C-026 as is; hold it; or open a new thread on having `yo init` capture build, test and deploy commands.
- Nothing is queued, no proposal is live.

## Human
> what files does yo touch i any repo?

## Human
what files does yo touch in any repo?

## Claude
From `cmd_init` in bin/yo, `yo init` in a project:
- Creates only if missing: `SPEC.md`, `RUNBOOK.md`, `scripts/ship.sh` (a pre-rename ship.sh is replaced).
- Always writes (managed): `scripts/yo`, `.claude/commands/yo*.md`, `.claude/agents/*.md`.
- Merges into: `.claude/settings.json` (hooks, status line, deny rules; an existing status line is kept), `CLAUDE.md` (one marked block, replaced on update), `.gitignore` (adds `work/talk-to-me/*/code/` and `work/try/*/tree/`).
- Creates `work/` with `changes/`, `talk-to-me/`, `try/`, `park/` (each with `.gitkeep`), `state.json`, `log.tsv`, `config.json`, `INDEX.txt`, plus `archive/`.
- With `--update` in a clean git tree it commits those changes as `update: yo init --update`.
Afterwards the hooks write only `work/`, `SPEC.md` (on approval) and, in the Yo repo, product files on build ([[C-026]]).

## Human
> What if there's already a spec md

## Human
What if there's already a SPEC.md

## Claude
`yo init` leaves it alone: the copy from `template/` happens only when `SPEC.md` is missing. Yo then treats that file as the spec as is.
- The first proposal's diff adds an `## Approvals` section at the end (`scripts/yo diff` creates it if absent), so the first approval touches the file's tail but nothing else.
- Hooks then make `SPEC.md` change only through `/yo-approved`; hand edits are caught by `/yo-enter` (if off) and the audit.
- Risk: if the file is not really a spec (a README-style file, or a product spec nobody keeps true), Yo will treat it as the source of intent anyway. Init does not check, warn or ask.
- Another risk: a different file name (`spec.md`, `docs/spec.md`) means init creates a second, empty `SPEC.md` beside it.
Possible fix, for a later proposal: init says when it adopted an existing spec, and warns on lookalike spec files. Not in [[C-026]].

## Human
> What if there's already a work directory

## Human
What if there's already a work directory

## Claude
Init never deletes anything, but it has no special care for a foreign `work/` (read from `cmd_init`, `migrate`, `make_index`):
- Other folders and files in `work/` are left alone.
- It adds `changes/`, `talk-to-me/`, `try/`, `park/` with `.gitkeep`, and creates `state.json`, `log.tsv` and `config.json` only if `state.json` is missing. If `work/state.json` already exists, init treats the project as an existing Yo one and runs the update and migrations on it.
- If those four folders already hold the repo's own files, Yo may read them as its items (headers, names) and `migrate` may rewrite headers or rename dated items it recognises; name clashes get `-2`.
- `work/INDEX.txt` is overwritten, and `work/` is where the hooks let Yo commands write, so the repo's own files there are exposed to the audit.
No check, warning or confirmation exists today. Same gap as the existing `SPEC.md` case: init should say what it found and adopt it only on a yes. Not in [[C-026]].

## Human
> where are we now

## Human
where are we now

## Claude
- Live: [[C-025]]. Candidate: [[C-026]], built and tested, not shipped. No proposal live, nothing queued.
- Open gaps found while discussing, none yet proposed: init adopts an existing `SPEC.md` or `work/` without asking; Yo has no record of how another repo builds or ships (sidestepped by C-026); empty `work/try/` created in other repos.
- Your move: `/yo-ship` C-026, hold it, or `/yo-propose` a fix for the init gaps.

## Human
> summarize this candidate

## Human
summarize this candidate

## Claude
[[C-026]], "Build, try and ship are only for the Yo repo; other projects get the spec side only".
- Spec: one new "Scope" bullet in section 10 (already in `SPEC.md`).
- Code (`bin/yo`): `is_yo_repo` (has `bin/yo` and `template/`); elsewhere the hook refuses `/yo-build`, `/yo-try`, `/yo-ship` with a `✗`; `/yo-approved` no longer queues a build or offers `/yo-build`; the status footer lists only spec-side commands.
- Tests: 46 pass, including new ones for the refusals and approval without a queue.
- Effect: the Yo repo behaves as before; every other project loses build, try and ship.
- Not done: empty `work/try/` still created by init.

## Human
> are we getting Claude responses but not showing everything to the user in yo mode?

## Human
are we getting Claude responses but not showing everything to the user in yo mode?

## Claude
Yes, by design, and it has hurt here. `CLAUDE.md` and [[SPEC]] section 9 say chat replies are a pointer plus one line, with the detail written to the thread file. So your questions like "describe what yo will do for other repos" or "explain it better" were answered in full only in this file; the chat showed two lines. You have to open the file to read the answer.
The cost saving is real, but for a question the answer is the product. Options for a later proposal: (a) in `/yo`, put the answer in chat and keep the file as the record; (b) keep it as is for commands that produce files (propose, build); (c) chat shows a short summary of up to about 8 lines plus the pointer. I'd pick (a)+(b).

## Human
> how does that help the user

## Human
how does that help the user

## Claude
For answers, mostly it doesn't. What it gives: a durable record in files, a quiet chat, and less context for later sessions. What it costs: you must open a file to read a reply, and replies I wrote in full never reached your screen. The benefit goes to the record, not the reader. For `/yo` questions, the answer should be in chat, with the file as the record. See the options in the previous note.

## Human
> Does it keep the context length shorter

## Human
Does it keep the context length shorter

## Claude
No, not within a session. The full answer is still generated and sits in context as my file-write call, plus its result, plus the short chat line, so it is slightly longer than just replying. Real savings come elsewhere: state in files lets you `/clear` and resume ([[SPEC]] principle 6), and wikilinks avoid bulk-reading history. So the short-reply rule saves nothing; the file-based state does.

## Human
> will context length increase if we also show the original response

## Human
will context length increase if we also show the original response

## Claude
Yes, a little. Showing the answer in chat means it is written twice: once in the file-write call, once as the reply. That adds roughly one copy of the answer per turn. Avoid it by answering in chat only and writing a two-line summary to the thread file (the record stays, the doubling goes). That also fits the [[C-026]]-era rule that chat is the reader's view and files are the record.

## Human
> no. The thread file is super important. Let's do something better. Let's maybe always have the same file also rewritten locally that holds the current yo conversation, whatever that is.

## Human
no. The thread file is super important. Let's do something better: always have the same file also rewritten locally that holds the current yo conversation, whatever that is.

## Claude
Agreed, and it can cost no context: a hook, not me, copies the open thread to one fixed path at the end of every `/yo` turn (the Stop hook already runs). Sketch:
- Path: `work/NOW.txt` (plain text so Obsidian's graph ignores it, like `INDEX.txt`; gitignored, since it is only a mirror of the thread).
- Content: the open thread's file, verbatim, newest turn last. With no open thread: the last thread, or a line saying none.
- You keep it open in a side pane or `tail -f`/`watch`, so you always read the full answer without knowing the thread's name; chat stays a pointer plus one line.
- No model tokens, no doubled answer, and the thread file stays the record ([[SPEC]] principles 5 and 7).
Open points for the proposal: whether `NOW.txt` is also written during propose/build/try/ship (showing the live change file), and whether it goes on the hook-managed list so Claude can't edit it.

## Human
> The idea being the user can always keep it open to the side of Claude?

## Human
The idea being the user can always keep it open to the side of Claude?

## Claude
Yes. One fixed file, `work/NOW.txt`, open in an editor pane or `tail -f` beside the Claude window, so the full conversation is always on screen with nothing to find. Most editors reload a file that changes on disk. Caveat: the copy happens at the end of each turn, so the newest answer appears when I finish, not while I write.

## Human
> can yo control it

## Human
can yo control it

## Claude
Yo controls the file, not the window. Hooks and scripts can write and rewrite `work/NOW.txt` every turn. They cannot place a pane inside Claude Code or force your editor to show it.
What Yo can offer:
- `yo watch`: a command you run once in a second terminal or tmux split; it prints the file and re-prints on change. This works anywhere, including over SSH.
- Open it once on request (for example `yo watch --open` calling `$EDITOR` or `xdg-open`); never automatic, since opening windows is the human's call.
- The status line (which Yo already owns) can show the first line of the latest answer, but it is one line, so it is a hint, not the conversation.
So: Yo guarantees the content is current; where you view it is yours.

## Human
> sounds good

## Human
sounds good

## Claude
Noted, no spec change yet. Agreed shape: a hook mirrors the open thread to `work/NOW.txt` each turn, and `yo watch` shows it live. Waiting for `/yo-propose`. [[C-026]] is still the unshipped candidate.

## Proposal
[[C-027]]: a hook mirrors the open thread to `work/NOW.txt` after each turn; `yo watch` shows it live. Chat replies unchanged.
