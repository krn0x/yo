---
id: whats-the-dif-b-w
type: thread
status: closed
date: 2026-12-09
title: what's the dif b/w build and ship
outcome: "spec changed [[C-019]]"
---
# what's the dif b/w build and ship

## Human
> what's the dif b/w build and ship

## Claude
**Build** makes the change; **ship** makes it real.

| | `/yo-build` | `/yo-ship` |
|---|---|---|
| Does | Claude writes code and tests on a side branch (`build/C-n`) | A script merges that branch into `main`, tags it `C-n`, records it |
| Result | A *candidate*: tested, but not live. `main` is untouched | The change is *live*; `main` is what is live |
| Can be thrown away? | Yes: a failed or replaced build costs nothing | Only by `/yo-ship rollback` |
| Who works | Claude, unattended, model tokens | A script (`scripts/ship.sh`), no model needed |
| Guard | Cannot touch `SPEC.md`; must cite the spec | Refuses an empty branch or uncommitted product files |

Why two steps: so you can look at, test or replace a build before it goes anywhere. Build is "make it match the spec", ship is "publish it". After `/yo-ship` you also run `python3 bin/yo init . --update` here only because this repo uses its own tool.

## Human
> wtf is this talk to me close? i keep getting this prompt suggestion from claude and i don't like it. can we get rid of this shit?

## Human
> wtf is this `/yo-talk-to-me close`? I keep getting it as a prompt suggestion and I don't like it. Can we get rid of it?

## Claude
Where it comes from: the hook adds a line to every `/yo` turn telling Claude "Close with the human's `/yo-talk-to-me close`" (`bin/yo`, the talk handler). Claude Code reads that context when it guesses your next message, so it keeps offering `close`. Since [[C-011]] threads close by themselves, that line is stale: the spec says the human never has to close a thread, and the hook still advertises it.

Fix, small, no spec change: delete that sentence from the hook text, remove `close` from the command argument hints, and drop it from the README. The command itself keeps working if you ever type it, but nothing mentions it, so it stops being suggested.

The other option is to retire `close` completely (typing it would say "no need, threads close themselves"); that is a spec change, `/yo-propose`.

I recommend the first: `/yo-build fix: stop advertising /yo-talk-to-me close`.

## Human
> why do we need it? if we dont' need it, get rid of it no?

## Human
> Why do we need it? If we don't need it, get rid of it, no?

## Claude
You are right that it is nearly dead. Its one remaining job: a `/yo` message continues the open thread, and a thread only closes on approval or when a build, try or ship starts. If you just chat (as in the last hour), every topic piles into the same thread until something closes it, and `close` was the way to say "new topic next".

So getting rid of it needs a replacement rule for "when does `/yo` start a new thread". Simplest:
- **`/yo` continues the open thread only while that thread has a live proposal** (you are revising it); otherwise every `/yo` opens a new thread and the previous one closes with "no change, moved on".
- `/yo-talk-to-me close` is removed (typing it says "no need, threads close themselves"), and every mention goes: hook text, command hints, README, spec.

Cost: a conversation of several messages becomes several thread notes (each message its own), unless a proposal is live. The thread note gets small, which matches "files stay small", but your Q-and-A messages spread across many notes.

Alternative: keep one thread per conversation and just stop mentioning `close` (the earlier fix).

This is a spec change (thread rules), so `/yo-propose` if you want the removal version; otherwise `/yo-build fix: stop advertising /yo-talk-to-me close` for the quiet version.

## Human
> explain to me, i don' tunderstand.

## Human
> Explain to me, I don't understand.

## Claude
Plain version. Every time you type `/yo`, Yo writes your message into a note file called a "thread". It keeps adding to the same note until the note is "closed"; then the next `/yo` starts a new note.

What closes a note: approving a change, or starting a build/try/ship. Nothing else. So if you only chat (like now), all the messages, "what's the dif b/w build and ship", "wtf is close", "explain to me", land in this one note, whatever the topic.

`/yo-talk-to-me close` was a button to end the note by hand. It is not needed to use Yo; it only tidies notes.

The annoying part is not the button, it is that Claude keeps *suggesting* it. That comes from a stale sentence in the hook.

Your choice, pick one:
1. **Just stop the suggestions.** Remove the sentence. The button still exists but nobody mentions it. Chat keeps piling into one note. Smallest change.
2. **Remove the button too** and make every `/yo` start its own note (except while you are revising a proposal). No `close` anywhere; more, smaller notes.

Say "1" or "2". For 1 use `/yo-build fix: stop advertising /yo-talk-to-me close`; for 2 use `/yo-propose`.

## Human
> what's the use of a button if i never use it? i won't use that shit. also, does yo-propose not need yo's if i want to continue teh convo?

## Human
> What's the use of a button if I never use it? And does `/yo-propose` not need several `/yo`s if I want to continue the conversation?

## Claude
**The button:** no use, so remove it.

**Your second question:** it is a good one and it changes my advice. `/yo-propose` needs an open thread, and a conversation is several `/yo` messages in a row. That works today *because* each `/yo` is added to the same open thread, so `/yo-propose` sees the whole conversation. My "every `/yo` opens a new thread" idea would have broken that (the proposal would only know the last message). So drop that idea.

Simplest, smallest rule:
- **Remove `close`** everywhere (hook text, command hints, README, spec). Typing it would just say "threads close themselves".
- **Nothing else changes.** `/yo` keeps adding to the open thread, so a conversation of any length can end in `/yo-propose`. The thread closes when you approve, or start a build, try or ship; then the next `/yo` is a new thread.
- Price: a stretch of pure chat with no build or approval stays in one note. Fine, since you never close by hand anyway.

This touches the spec (thread rules), so `/yo-propose` it. Nothing to decide on your side beyond saying so.

## Human
> answer me with a yes or no. if i say yo-propose and you propose something, should i reply with a slash yo or just reply as if i'm interacting with regular claude?

## Human
> Yes or no: after `/yo-propose`, do I reply with a slash `/yo`, or as if talking to regular Claude?

## Claude
Yes, reply with `/yo`. Plain text is rejected by the hook; every message starts with a command.

## Human
> can you confirm that yo-talk-to-me close is a useless thing, and we know when to close a yo or a yo-talk-to-me? if we know,w hat is it that we know?

## Human
> Confirm that `/yo-talk-to-me close` is useless, and that we know when to close a `/yo` or `/yo-talk-to-me`? If we know, what is it that we know?

## Claude
**Confirmed: `close` is useless in practice.** `/yo` and `/yo-talk-to-me` are the same command, so there is one kind of thread.

**What we know about closing, exactly:**
1. `/yo-approved` closes the thread the proposal came from (outcome: spec changed, with the change number).
2. `/yo-build`, `/yo-try` or `/yo-ship` starting closes whatever thread is open (outcome: no change, moved on).
3. Nothing else closes a thread. After a close, the next `/yo` opens a new thread.

**What we do not know:** when a pure conversation is "over". No event says so, so such a thread simply stays open until 1 or 2 happens. That is harmless: it is a note file, and the next `/yo` just adds to it.

So the only thing `close` did was force a new note for a new topic. You do not want that, so remove it (a small `/yo-propose`, or the quiet version with `/yo-build fix:`).

## Human (notes for the proposal)
> remove close everywhere

## Proposal
[[C-018]]: remove `/yo-talk-to-me close` everywhere (hook text, command hints, README, spec). Typing it gets a `✗` saying threads close by themselves. Nothing else about threads changes: `/yo` keeps adding to the open thread, which closes on approval or when a build, try or ship starts.

## Human
> with the same change, also remove the synonym yo-talk-to-me, because yo suffices

## Human
> With the same change, also remove the synonym `/yo-talk-to-me`, because `/yo` suffices.

## Claude
Yes, fold it in. I cannot edit [[C-018]] from a `/yo` message; the next `/yo-propose` makes a new change that replaces it, covering both.

What it would be:
- **`/yo` is the one command** for conversation. `/yo-talk-to-me` typed gets a `✗` "use /yo" (like the other retired names).
- Every place the spec, hook, footer, command files, README and templates say `/yo-talk-to-me` says `/yo`. The command file `yo-talk-to-me.md` is deleted from the template and from `.claude/` by `init --update`.
- Internal names change too: the running-command name in `state.json` and in `log.tsv` becomes `yo`; the update maps the old saved name.
- `/yo-talk-to-me close` goes with it (as in [[C-018]]).

Cost: a bigger rename than the first change, touching the spec in many lines, but nothing in how you work changes: you already type `/yo`. Send `/yo-propose` and I will draft the combined change.

## Proposal
[[C-019]] replaces [[C-018]]: `/yo` is the only command for conversation. `/yo-talk-to-me` is removed (typing it gets a `✗` "use /yo"), and so is `close` (a thread closes by itself; `/yo close` would just be a message). The spec says `/yo` everywhere it said `/yo-talk-to-me`.

The build will also have to rename the internal command name (`yo-talk-to-me` to `yo`) in the hooks, state, footer, command files, templates and tests, and `init --update` will delete the old command file and map the saved name.
