---
id: every-interaction-with-the-human
type: thread
status: closed
date: 2026-12-09
title: every interaction with the human should show a beautiful yo banner, preferably t
outcome: "spec changed [[C-024]]"
---
# every interaction with the human should show a beautiful yo banner, preferably t

## Human
> every interaction with the human should show a beautiful yo banner, preferably to the left, and actual messages to the right after a vertical line

## Notes
Prototype: `code/banner.py` draws a 3-line `yo` mark on the left, a `│`, and the wrapped message on the right.
- Hook messages (blocks, denials, `/yo-approved`, `/yo-status`): the hook builds the text, so it can always carry the banner. Feasible.
- Claude's own replies: only an instruction in `CLAUDE.md`, so soft, and it costs tokens on every reply. The side-by-side layout breaks unless the reply sits in a code block, which loses Markdown links and bold.
- Open: banner on hook messages only, or also ask Claude to wrap its replies?

## Human
> all messages

## Decision
All messages: hook messages get the banner from code; Claude replies get it by a `CLAUDE.md` rule, written in a code block (soft, loses links and bold). Open: a hook cannot rewrite Claude's reply, so a missed banner is only visible, not blocked.

## Human
> make the banner small letters

## Human
> i mean lower case

## Proposal
[[C-024]]: the lowercase yo banner with a vertical line on every hook message and, by a CLAUDE.md rule, on Claude replies.
