---
id: do-we-really-need-yo
type: thread
status: closed
date: 2026-12-10
title: do we really need yo-enter? can't it be just yo?
outcome: "spec changed [[C-036]]"
---
# do we really need yo-enter? can't it be just yo?

## Human
> do we really need yo-enter? can't it be just yo?

## Claude
Dropping `/yo-enter`: yes, possible. While Yo is OFF the hook already looks only for `/yo-enter`; it could look for `/yo` instead. `/yo` while off would turn Yo on, say if `SPEC.md` changed while off (what `/yo-enter` reports today), then open or continue the thread as usual.
- Gain: one command fewer (10), and you re-enter by starting to talk, which is what you do next anyway.
- Risk: a `/yo` typed while off to talk to plain Claude would switch Yo on. That is cheap to undo (`/yo-exit`).
- Needs a spec change in sections 6 and 7 and the hook; keep `/yo-enter` as an accepted alias or retire it with a pointer, as for the old names.

## Claude
Proposal drafted: [[C-035]]. `/yo` while off turns Yo on, reports a spec change made while off, then goes on as a normal `/yo`; `/yo-enter` is retired and answers "use /yo". Ten commands.

## Human
> make sure claude understands that and can answer questions about yo when yo is not entered.

## Claude
Answering about Yo while it is off: today `CLAUDE.md` only points to `yo-work/rules.md`, and the OFF bullet there says the rules are suspended. Nothing tells Claude what Yo is, that `/yo` turns it on (after [[C-035]]), or that it should answer plainly. This session showed it: I used the Yo mark while off and had to check the status first.
- Put three plain lines in the `CLAUDE.md` block (always loaded, on or off): what Yo is in one sentence; when off, answer questions about Yo normally from `SPEC.md` and `yo-work/rules.md`, without the mark, and say `/yo` turns it on; check `yo-work/scripts/yo status` before replying if unsure.
- Update the OFF bullet in `rules.md` to match: off suspends the workflow rules and the mark, not knowledge of Yo.
- No hook injection while off: the spec says messages go to Claude unchanged, and it would cost tokens on every message.
- Part of the [[C-035]] build, or its own change if the proposal is already approved.

## Claude
Redrafted as [[C-036]] (withdraws [[C-035]]): C-035 plus the rule that Claude knows Yo while it is off (a pointer block in `CLAUDE.md` that is always loaded; plain answers, no mark; `/yo` turns it on).
