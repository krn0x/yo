# Yo

A command-driven workflow for Claude Code plus a wikilinked work log of everything you do with Claude. No wrapper: you keep using `claude`. Spec: [SPEC.md](SPEC.md).

## Use it in any project
```
./install.sh                 # once: puts `yo` on PATH
cd your-project && yo init     # installs commands, hooks, scripts, work/ wiki
claude                       # start a session; every message must begin with a command
```
`yo init --update` refreshes managed files and, in a git repository whose tree was clean, commits them as `update: yo init --update` (with uncommitted work present it commits nothing and says so). Nothing runs in projects without `work/state.json`.

## Commands
`/yo-talk-to-me` (or `/yo`) discuss the spec, no proposals · `/yo-propose [notes]` Claude drafts one proposal from the thread · `/yo-rejected [reason]` reject the live proposal, thread stays open (hook, no model) · `/yo-approved` apply the live proposal to SPEC.md (hook, no model) · `/yo-build` (the approved change, or `fix: defect`) · `/yo-try` · `/yo-ship` (the candidate; `rollback` reverts) · `/yo-park-it kind: text` (hook, no model) · `/yo-status` the state (hook, no model). A thread closes by itself when a change is approved or a build, try or ship starts (`/yo-talk-to-me close` still works but is never needed). Ask a question with `/yo` too: there is no separate command for it (`/yo-tell-me` is retired; its old question-and-answer pairs are merged into one `work/qna/QNA-n.md` each by `yo init --update`). No command takes a number.
The commands before the rename (`/talk-to-me`, `/approved`, `/ship-it`, `/clauder-exit` ...) are refused with a `✗` that names the new one.
Replies the hook gives without a model call (`/yo-park-it`, `/yo-approved`, `/yo-rejected`, `/yo-status`, `/yo-talk-to-me close`, every rejection) start with `✓` (done) or `✗` (rejected). Claude Code labels all of them "blocked by hook"; the mark tells you which it was.

`/yo-exit` turns Yo off so you can use regular Claude Code in the same folder; `/yo-enter` turns it back on and warns if `SPEC.md` changed meanwhile. Both are answered by the hook, and the off state survives new sessions.

While `/yo-build`, `/yo-try` or `/yo-ship` runs, only `/yo-park-it` and `/yo-status` are accepted; answer its questions with `/<cmd> reply: ...` or `/<cmd> abort`.

## The wiki
`SPEC.md` ends with an Approvals list: one `[[C-n]]` line per approved proposal, added to each proposal's diff by `scripts/yo diff`, so the spec has edges to its decisions in the graph.
`work/INDEX.txt` lists every item with status and backlinks. It is plain text on purpose: a Markdown index would link to every item and swamp Obsidian's graph. A change has one number, `[[C-012]]`, from proposal to release (that number is also its tag); threads, experiments and parked items are named by their title, such as `[[pricing]]` (the date is in the file's header; a clash gets `-2`, and so does a name Obsidian would treat as `SPEC` or `README`; `yo init --update` drops the date from older names). Records from before this scheme (`P-`, `B-`, `V-`, `T-`...) stay as history. Wikilinks work in Obsidian. `scripts/yo show|links|check`.

## What is enforced
Hooks: reject non-commands and illegal moves, assign numbers and names, record text verbatim, block writes outside the command's allowlist. Bash writes are not path-gated, so a post-turn audit compares each turn's changed files with the allowlist, logs `violation` lines in `work/log.tsv` and shows `⚠ n file(s)` in the footer. It detects and does not revert.

## File names
No two Markdown files share a name, so each wikilink is one node: `<experiment>-result.md`; a thread's scratch copy of the spec is `<thread>-SPEC.txt`, plain text so it is not a graph node; header links are quoted. `yo init --update` runs `scripts/yo migrate`, and upgrades projects that still use the old name `clauder`, which renames old files and quotes old headers.

## Releasing
`scripts/ship.sh` merges the candidate, tags it with its change number, deploys and commits its own state; it refuses a candidate with no product commits. `scripts/ship.sh rollback` reverses the product files of the live merge, not `work/` or `SPEC.md`.

## Test
`python3 -I -m unittest discover -s tests`
