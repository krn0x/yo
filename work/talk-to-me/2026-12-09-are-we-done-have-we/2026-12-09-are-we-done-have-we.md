---
id: 2026-12-09-are-we-done-have-we
type: thread
status: closed
date: 2026-12-09
title: are we done? have we built the ultimate yo for those who want to work with one S
outcome: "spec changed [[C-015]]"
---
# are we done? have we built the ultimate yo for those who want to work with one S

## Human
> are we done? have we built the ultimate yo for those who want to work with one SPEC.md? what is yo, even?

## Claude
**What Yo is.** A small rule set, enforced by hooks, for working with Claude Code on a project whose only source of intent is one `SPEC.md`. Every message you type starts with a command; the commands form one path: talk (`/yo`) → `/yo-propose` (a diff against `SPEC.md`, as a numbered change) → `/yo-approved` (a hook applies exactly that diff, no model) → `/yo-build` (code on a branch) → `/yo-ship` (merge, tag, record), with `/yo-try` for throwaway experiments and `/yo-park-it` for ideas. Everything is a small wikilinked file under `work/`, so it is readable without Claude. Claude cannot change the spec, start a build or release on its own, or write outside the current command's allowlist.

**Are we done?** The core is: 14 changes shipped this way, 36 tests pass, the loop has been used end to end. Honest gaps, in order of size:
1. **Never lived through in this repo:** `/yo-try` and a real `/yo-ship rollback` (both are only tested in a scratch project), which the spec's own live-check step asks for.
2. **Spec drift:** section 13 still says "Decided: per-type counters", which is no longer true (one `C-n` per change). A one-line proposal fixes it.
3. **Unverified:** whether Obsidian's graph behaves as you want now (SPEC.md big, no index node); you are the one who can check.
4. **Weak spot by design:** writes through Bash are detected after the turn, not blocked.

**The ultimate Yo?** For a one-person, one-`SPEC.md` workflow, close. Whether it is the ultimate depends on you using it for a real feature; most remaining changes will be small friction fixes like the ones you have been finding. I would not add features now.

Suggested next: `/yo-propose` the section 13 correction, and run one `/yo-try` for real.

## Human (notes for the proposal)
> the section 13 correction. the obsidian graph still looks too busy. i think the SPECs you create inside each thread shouldn't show in the graph. and don't ask me to configure obsidian for it.

## Proposal
[[C-015]]: (1) the scratch copy of the spec in a thread's `code/` is `<thread>-SPEC.txt`, not Markdown, so Obsidian does not draw it; `yo init --update` renames the existing `-SPEC.md` copies to `.txt` (no Obsidian setting involved). (2) Section 13 is corrected: one number per change and names by date and title, instead of "per-type counters".

Other graph noise I can see and did not include: the old `P-`, `B-`, `V-`, `T-` records (history, many nodes) and the per-thread folders. Say if you want those quieter too.
