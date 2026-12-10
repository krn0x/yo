---
id: i-tried-yo-try-for
type: thread
status: closed
date: 2026-12-09
title: i tried yo-try for the first time and it didn't work.
outcome: "spec changed [[C-025]]"
---
# i tried yo-try for the first time and it didn't work.

## Human
> i tried yo-try for the first time and it didn't work.

## What I saw
First real run of `/yo-try` ([[that]], result in `work/try/that/that-result.md`):
- The experiment, its worktree and the variant worked up to the point where I asked you for a manual check.
- Your `/yo-try abort` was not treated as an abort. The hook answered "Experiment abort", as if `abort` were a new idea, but no `work/try/abort/` appeared, no line for it is in `log.tsv`, and `state.json` still showed `that` running with `awaiting: false`. So the stop hook had not marked it as waiting for you, and the reply and abort path did not match.
- I had to close it by hand with `scripts/yo finish that`.
- Not diagnosed: why the stop hook did not set `awaiting`. No fix tried.

## Human
> i said yo-try that to mean you should try what we were discussing: remove the userpromptsubmit label from teh hook's text. but forget it now.

## Human, later
The human meant by `/yo-try that`: try removing the "UserPromptSubmit operation blocked by hook:" label from hook messages, and dropped it. So the abort was not a bug in `/yo-try`; the `awaiting` question above stays undiagnosed and is dropped too.

## Human
> tell me how to get started with yo in an existing repo with a SPEC.md and a totally different workflow.

## Getting started in an existing repo with its own SPEC.md and workflow
1. `./install.sh` here once, then in the target repo: make a branch, run `yo init`. It keeps your `SPEC.md` (only writes a template if none exists), adds a managed block to `CLAUDE.md`, merges hooks and deny rules into `.claude/settings.json`, adds `scripts/yo`, `scripts/ship.sh`, `RUNBOOK.md`, `.claude/commands/`, and `work/`.
2. Check conflicts by hand: your existing hooks, `CLAUDE.md` rules, and any `scripts/test.sh` or `scripts/deploy.sh` (`ship.sh` runs them if present).
3. Commit that branch. Start `claude`; every message must begin with a command.
4. `/yo` to talk through where `SPEC.md` and the old workflow disagree. `/yo-propose`, then `/yo-approved` to make the spec say what the product should do. Yo needs no particular spec layout.
5. `/yo-build` builds from the approved change; `/yo-ship` merges and tags it `C-n`. Use `/yo-exit` to drop back to normal Claude Code any time.
Untested by me: I haven't run `yo init` on a repo that already has its own hooks.

## Human
> i'm building this thin so that i can use it in other repos.

## Human
> how does any repo get yo

## Proposal
[[C-025]]: document how any repo gets Yo (clone, install.sh, `yo self-update`).

## Human
> are we going to publish to github wit this change or what?
