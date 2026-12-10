---
id: thread-3
type: thread
status: closed
date: 2026-12-10
title: thread-3
outcome: "spec changed [[C-038]]"
---
# thread-3

## Human


## Human
> i saw that yo-ship doesn't carry the yo banner. i want that. it should  never be teh case that yo is on and a reply to the use doesn't carry the banner in the usual style.

## Claude
Banner on every reply while Yo is on. You are right, and the cause is clear: in `/yo-ship` (and `/yo-build`) I wrote plain sentences before and between tool calls ("What ships: ...", "I'm committing the records first"), and only the last reply carried the mark. The rule in `rules.md` is soft and I read it as covering the closing reply.
- **Rule fix (soft):** every piece of text I write while Yo is on, including a statement made before a tool call, is a banner block. No bare sentences. Put into `rules.md`, the command files and the spec's banner paragraph.
- **Hard check on the last reply:** the Stop hook reads the final assistant message from the transcript and, if it is not a banner block, blocks the stop and tells Claude to resend it in the banner. This relies on the hook seeing the transcript (the hook input has a `transcript_path`; unverified here), so the check has to be tested live first.
- **Cannot be enforced:** text between tool calls inside a turn, because no hook sees it. The rule covers it, so the practical guard is to say less before tool calls.
- Spec change: section 7 says today "(a rule in `CLAUDE.md`, so soft: the hook cannot rewrite a reply)"; it would become soft for narration, hard for the final reply.

## Human
> also, when yo is off, it should never be the case that the yo-banner appears. also, when yo is on, you should make it clear that the user has turned on yo, and yo is helping him/her with spec-driven development inside claude. when asked who are you, it should be very clear that yo is answering inside claude. comments?

## Claude
Comments on three more points (for one proposal with the banner rule above):
1. **No banner while off.** Two leaks today: my own replies when I forgot the status (soft rule, now written into `CLAUDE.md` and `rules.md` as "no mark while off"), and the hook's own `/yo-exit` confirmation, which is drawn with the banner at the moment Yo turns off. Fix: that one confirmation is plain text, no mark. The status line `yo │ OFF` is not the banner and can stay. Enforcement for my replies stays soft; a Stop-hook check can be made to run both ways (banner required when on, absent when off).
2. **Make it clear Yo is on and what Yo is.** When `/yo` turns Yo on, and at the first reply of a session where it is on, one banner line says: Yo is on; you are working on `SPEC.md` with Claude under Yo (spec-driven development inside Claude Code). Short, once per session, not on every reply.
3. **"Who are you?"** The accurate answer, which I would put in `rules.md` as the required one: "I'm Claude (the model in this Claude Code session), working under Yo, the spec-driven workflow you turned on. Yo is the hooks, scripts and rules around me; I answer inside it." The point to keep honest: Yo is not a separate AI, so it must not claim to be; it is a mode Claude works in, and the answer says both.

## Human
> good, and one more thing: when the hook doesn't pass the prompt to claude, i'm not sure if anything is getting logged in the threads. it should. also, the user should know that things worked (for e.g. in yo-approved i get no indication that it worked).

## Claude
Checked: what a hook-answered command leaves behind. `log.tsv` gets a line for each (including `/yo-approved`, `/yo-rejected`, `/yo-exit`), and an approval sets the thread's header to `closed`, `outcome: spec changed [[C-n]]`. But the thread **body** gets nothing: no line for `/yo-approved`, `/yo-rejected`, `/yo-park-it`, `/yo-status`, or the message the hook showed you. The record you read in `NOW.txt` is therefore missing exactly those turns.
- **Fix (proposal):** whenever the hook answers a command, it appends the human's command and the hook's reply to the open thread; when approval has closed the thread, to the change file. `NOW.txt` then shows them too.
- **No sign it worked:** the hook's `✓` reply is sent as a "blocked by hook" message. I cannot verify how your client shows it; on remote control it may not show at all. That is plausibly what you saw. Options: (a) keep the hook reply and also write it into the thread and `NOW.txt` (above); (b) for the commands that matter (`/yo-approved`, `/yo-rejected`), let the prompt through with the result in the context and have Claude confirm in the banner, at the cost of a model turn. I lean to (a) plus (b) for approve and reject only. Needs a look at what your client displays before choosing.

## Human
> on the terminal and claude.ai/code on my laptop/desktop i do see the yo banner and everything. on the phone i see nothing.

## Claude
So the hook's reply shows on the terminal and claude.ai/code but not in the phone app: a "blocked by hook" message is something the phone client does not render. Yo cannot change that; only a message written by Claude reaches the phone.
- **Proposal: a config switch `reply_via` in `yo-work/config.json`:** `hook` (today, default) or `claude`. With `claude`, the hook does the work (approve, reject, park, exit, status) and writes the result, then lets the prompt through with the exact reply text in the context; Claude repeats it verbatim inside the banner, one short turn. No judgement left to Claude, so it stays reliable. Cost: a model turn per such command.
- Either way the hook also appends the command and its reply to the thread (or the change file), so `NOW.txt` shows it.
- Open: should `/yo` on the phone switch to `claude` by itself? The hook cannot see which client is typing, so the human sets it; `/yo-status` shows the current value so it is not forgotten.

## Human
> any possibility that claude doens't run the hook correctly?

## Claude
Can the hook fail to run or fail quietly? Yes, and today most failures are silent, because they fail open (the prompt goes through unenforced):
- **Hook script crashes.** `cmd_hook` has no guard around the handler, so a bug raises, exits with an error other than "block", and Claude Code treats that as a non-blocking error: the message reaches Claude with no rule applied.
- **Hook cannot find the project** (`find_root` returns nothing: wrong working directory, `yo-work/state.json` missing): it returns silently, no enforcement.
- **Not loaded:** settings edited in a running session take effect after a restart; hooks may need the project trusted; `python3` or the path in `$CLAUDE_PROJECT_DIR` can be missing on another machine or in a cloud session; a user or managed setting can disable hooks.
- **Timeouts** on a slow machine, same fail-open outcome.
Defences, cheapest first: (1) a rule in `rules.md` and the command files: if a message starts with a Yo command and Claude sees no `[yo]` line in its context, the hook did not run; say so in a plain sentence and do nothing else. Today only the hook-answered command files say this. (2) The hook's own errors are caught, logged to `log.tsv` as `hook-error`, and shown in `/yo-status`, and a prompt-hook error blocks instead of passing the message. (3) The audit already catches file writes outside the allowlist after the fact, which covers a missing pre-tool hook.

## Human
> no, forget the phone for now

## Claude
Phone dropped for now: no `reply_via` setting. Kept: the hook records each command and its reply in the thread (or change file); the banner on every reply while on, none while off; Yo introduces itself once when on; the "who are you" answer; and the hook-failure defences.

## Claude
Proposal drafted: [[C-037]]. Banner on every piece of text while Yo is on (Stop-hook check on the last message), none while off, `/yo-exit` confirmation plain; "who answers" introduction and "who are you" answer; the hook appends each command and reply to the thread; the hook catches its own errors, and Claude says so when no `[yo]` line shows. Full proposed spec for reading: `yo-work/talk-to-me/thread-3/code/thread-3-SPEC.txt`.

## Human
> one more thing. i need to be able to see the full text of the new SPEC.md you're proposig. See, I'm going to use yo to do spec-driven development which means the spec is the main thing I need to have open at any given point of time. I'm getting yo to help me build that spec, that's it. So I need a "yo proposal" command or something which can show me the latest proposal it should auto update when something changes, all in the terminal.

## Claude
Seeing the full proposed spec, live, in the terminal: today only `yo watch` (the thread) exists, and the full text of the new spec exists only as my scratch copy in `code/`. Proposal: a terminal command `yo spec`, like `yo watch`, run in a second terminal, no model call.
- **What it shows:** the whole `SPEC.md` as it would be if the live proposal were approved (the diff applied to a temporary copy), with added lines in green and removed lines struck or red, and a header line "proposal [[C-037]]: 44 lines changed". When no proposal is live it shows the current `SPEC.md` unmarked, so the spec is always on screen.
- **Updates itself:** it polls `SPEC.md`, `state.json` and the live change file, like `yo watch`, and redraws when any changes (a new proposal, an approval, a rejection). The scroll position resets on a redraw; for a long spec use `yo spec --diff` (changed hunks only) or pipe to `less -R`.
- **File form for editors:** the hook also writes `yo-work/PROPOSED.txt` (the same text, plain, gitignored, hook-managed) at the end of every turn, like `NOW.txt`, for an editor pane or sending to a phone.
- **Not a slash command:** `/` commands go through Claude Code and cost a turn; this is a viewer for you, so it is a shell command.
- Spec impact: section 10 ("Reading beside Claude") gains `yo spec` and `PROPOSED.txt`. Needs `patch` (already used by `/yo-approved`).

## Claude
Redrafted as [[C-038]] (withdraws [[C-037]]): C-037 plus `yo spec` (the full proposed spec, changes in colour, redrawn on change; `--diff`) and `yo-work/PROPOSED.txt` written by the hook.
