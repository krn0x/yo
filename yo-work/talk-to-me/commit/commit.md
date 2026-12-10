---
id: commit
type: thread
status: closed
date: 2026-12-09
title: commit
outcome: "spec changed [[C-021]]"
---
# commit

## Human
> commit

## Human
> beautify all messages which get printed when an operation is blocked by the hook. Currently it's raw.

## Findings
Two block paths in `scripts/yo`, both plain one-line strings:
- Prompt blocks: `block()` (~l.550) emits `✗ msg` + the footer. About 15 call sites: missing command, unknown command, renamed command, still-running, abort, reject, approve.
- Write blocks: `on_pretool` `deny()` (~l.925) emits `yo: <why>` with no footer, no hint of what to do next. Three cases: protected file, no active command, outside the allowlist.

## Idea (not a proposal)
- One shared renderer: a title line (`✗ Blocked`), the reason, a `Try:` line with the legal next commands, then the footer. `ok` messages keep `✓`.
- Write denials name the file, the active command, and what that command may write, and say which command could.
- Wrapped, short lines. Plain text, no colour codes: the UI shows this as text.
- Open: should the footer also go on write denials?

## Human (notes for the proposal)
> . and also drop the 'Pending: blah blah' line from every reply if it doesn't harm you. For me it's useless, and that's harm.

## Human
> what's a block message and what's a footer?

## Human
> show me how the output is going to look if i accept it

## Human
> are you sure you're making a change that is human-apperciable?

## Human
> please make it likeable by humans

## Human
> please make it likeable by humans

## Mockup
Friendlier wording, one sentence of what happened, why, one next step: `work/talk-to-me/commit/code/messages-mockup.txt`. C-020 only sets the layout; this would be its wording.

## Proposal
[[C-021]] replaces [[C-020]]: plain-language wording for every block and denial, footer dropped from replies.
