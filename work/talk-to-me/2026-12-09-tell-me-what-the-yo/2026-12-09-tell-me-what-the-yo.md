---
id: 2026-12-09-tell-me-what-the-yo
type: thread
status: closed
date: 2026-12-09
title: tell me what the yo line above "auto mode on" summarises even, and whether that'
outcome: no change, moved on
---
# tell me what the yo line above "auto mode on" summarises even, and whether that'

## Human
> tell me what the yo line above "auto mode on" summarises even, and whether that's not too much info with overlapping meanings.

## Claude
The `yo │ ...` line is the status line Yo adds to Claude Code. It shows the state in `work/state.json`, with these fields:
- **mode:** `idle`, or the command that is running (`yo-build C-012`, `(waiting)` if it needs your reply); `OFF` when Yo is off.
- **thread:** `open` if a thread is open.
- **proposal:** the one proposal waiting for your `/yo-approved` or `/yo-rejected`.
- **build:** how many approved changes are queued to build.
- **candidate:** the built change waiting for `/yo-ship`.
- **live:** the change that is live.

Overlap, yes, three ways:
1. The reply footer (`Pending: proposal 0/1 · to build N · candidate 0/1 · next: ...`) says the same things in other words, so every reply repeats the status line.
2. `build` (queued) and `candidate` (built) are two stages of one change moving along, and `thread` and `proposal` are two stages of one idea.
3. `live` is history, not something waiting for you.

Minimal version (recommended): show only what asks something of you, plus the mode.
`yo │ idle │ C-014 proposed: approve or reject │ live C-013`
`yo │ idle │ C-014 built: ready to ship │ live C-013`
`yo │ idle │ nothing waiting │ live C-013`
Thread and queue counts drop out (they stay in `/yo-status` and the footer). That is a visible-behaviour change to a soft guardrail, not a spec clause, so `/yo-build fix:` could do it; `/yo-propose` if you want the exact line in the spec.
