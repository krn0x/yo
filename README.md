# Yo

Claude's memory is an unreviewed set of notes the model writes and consults at its own discretion; Yo adds a provenance-typed graph, written deterministically by hooks from the human's verbatim words and human-approved changes, versioned against one source of truth (`SPEC.md`), and injects each item's linked neighbours into the model's context on every command.

A command-driven workflow for Claude Code plus a wikilinked work log of everything you do with Claude. No wrapper: you keep using `claude`. Spec: [SPEC.md](SPEC.md).

`yo init` seeds the graph in `.yo/known/`: one note per Claude memory for the project (verbatim, links kept) and one per document (path, a one-line purpose, links to what it mentions), all marked unreviewed and ranked below `SPEC.md` and approvals. The first `/yo` asks you to correct the purposes. Conversation history is never read.

## Use it in any project
```
./install.sh                 # once: puts `yo` on PATH
cd your-project && yo init     # installs commands, hooks and the .yo/ folder; learns the project from its documents (never its code) and leaves one proposal: a first SPEC, or a Build and release section
claude                       # start a session; every message must begin with a command
```
`yo init --update` refreshes managed files and, in a git repository whose tree was clean, commits them as `update: yo init --update` (with uncommitted work present it commits nothing and says so). Nothing runs in projects without `.yo/state.json`.

## Commands
`/yo` discuss the spec, no proposals · `/yo-propose [notes]` Claude drafts one proposal from the thread · `/yo-rejected [reason]` reject the live proposal, thread stays open (hook, no model) · `/yo-approved` apply the live proposal to SPEC.md (hook, no model) · `/yo-build` (the approved change, or `fix: defect`) · `/yo-try` · `/yo-ship` (the candidate; say "roll it back" to go back) · `/yo-park-it kind: text` (hook, no model) · `/yo-status` the state (hook, no model). A thread closes by itself when a change is approved or a build, try or ship starts (there is nothing to close by hand). Ask a question with `/yo` too: there is no separate command for it (`/yo-tell-me` is retired; its old question-and-answer pairs are merged into one `.yo/qna/QNA-n.md` each by `yo init --update`). No command takes a number.
The commands before the rename (`/talk-to-me`, `/approved`, `/ship-it`, `/clauder-exit` ...) are refused with a `✗` that names the new one.
The hook does the work for `/yo-park-it`, `/yo-approved`, `/yo-rejected`, `/yo-status`, `/yo-exit` and every refusal itself and shows the result directly, with no model turn; it starts with a green `✓` (done) or a red `✗` (refused). On the phone (Remote Control), where hook messages do not show, set `"relay": true` in `.yo/config.json`: the hook then hands the result to Claude, who repeats it word for word (no tools in that turn; the Stop hook checks the text). Claude Code cannot tell the phone from the terminal, so this is a switch you flip. Every Yo message has the small yo mark on top and the text below it, so it wraps on a narrow screen. The first reply of each session starts with a three-line welcome, and replies use plain words ("ready to ship", "the live version").

`/yo-exit` turns Yo off so you can use regular Claude Code in the same folder; `/yo` turns it back on, warns if `SPEC.md` changed meanwhile, and carries on as a normal `/yo`. `/yo-exit` is answered by the hook with no model call, and the off state survives new sessions.

While `/yo-build` or `/yo-ship` runs, only `/yo-park-it`, `/yo-status` and `/yo-try` are accepted; when it waits for you, say the same command again with a sentence (`/yo-ship go ahead but skip the tests`); Claude reads it, including "stop" and "roll it back". `/yo-exit` clears a command left as running.

## The wiki
`SPEC.md` ends with an Approvals list: one `[[C-n]]` line per approved proposal, added to each proposal's diff by `.yo/scripts/yo diff`, so the spec has edges to its decisions in the graph.
`.yo/INDEX.txt` lists every item with status and backlinks. It is plain text on purpose: a Markdown index would link to every item and swamp Obsidian's graph. A change has one number, `[[C-012]]`, from proposal to release (that number is also its tag); threads, experiments and parked items are named by their title, such as `[[pricing]]` (the date is in the file's header; a clash gets `-2`, and so does a name Obsidian would treat as `SPEC` or `README`; `yo init --update` drops the date from older names). Records from before this scheme (`P-`, `B-`, `V-`, `T-`...) stay as history. Wikilinks work in Obsidian. `.yo/scripts/yo show|links|check`.

## Experiments
An experiment stays open until you end it: every `/yo-try <text>` while one is open continues it, across messages and sessions, and the status line and the reply footer start with `trying: <name>` so you know. You never name one: with none open, Claude reads your message and resumes a past experiment or starts a new one with a name it chooses. You end it in words (`/yo-try done, it works` or `/yo-try stop, credits ran out`); Claude records the outcome in its title and never ends one itself. Only one is open at a time, and it runs alongside `/yo`, builds and ships. Experiments are kept, never thrown away: each lives in `.yo/try/<name>/` with its worktree in `tree/`, and neither Yo nor Claude removes either. The result file has fixed sections (Outcome, What was done, Where things are, How to continue, Cost and credentials, Key numbers), and related items match its Outcome line, so Claude finds and resumes past experiments.

## What is enforced
Writes outside the project are held back (except the temp folder, this project's memory folder under `~/.claude/projects/` and `~/.claude/plans/`). A `- Protect:` line in Build and release lists paths and command words Yo must never touch (for example `~/projects/app-live, systemctl, rsync`); init proposes one from the documents and `CLAUDE.md`. The tool hook refuses any shell command or write that names one, even while Yo is off, and approval refuses a Test or Deploy command that does. It is a tripwire, not a sandbox: a script can reach a protected path without naming it, so try Yo on a precious project in a clone with no remote. `yo init` commits its `CLAUDE.md` block alone (unless you had uncommitted edits there).

Hooks: reject non-commands and illegal moves, assign numbers and names, record text verbatim, block writes outside the command's allowlist. Bash writes are not path-gated, so a post-turn audit compares each turn's changed files with the allowlist, logs `violation` lines in `.yo/log.tsv` and shows a `⚠` line in hook messages and `/yo-status`. It detects and does not revert.

## File names
No two Markdown files share a name, so each wikilink is one node: `<experiment>-result.md`; a thread's scratch copy of the spec is `<thread>-SPEC.txt`, plain text so it is not a graph node; header links are quoted. `yo init --update` runs `.yo/scripts/yo migrate`, and upgrades projects that still use the old name `clauder`, which renames old files and quotes old headers.

## Releasing
`.yo/scripts/ship.sh` tests the candidate on its build branch, merges it into the main branch, tags it with its change number and deploys. It runs only `.yo/scripts/test.sh` and `deploy.sh`, which Yo generates from the spec's Build and release lines `- Test: `cmd`` (or `- Test: none`) and `- Deploy (outward): `cmd``, at init and at every approval. It refuses: no test step, no product commits, a main branch that moved since the build started, a missing main branch. The main branch is found at init (`main`, else `master`, else the current branch) and kept in `.yo/config.json`. `.yo/scripts/ship.sh rollback` reverses the product files of the live merge, not `.yo/` or `SPEC.md`.

## Test
`python3 -I -m unittest discover -s tests`

`yo uninstall` removes everything Yo added: the .yo/ folder and a few marked files Claude Code needs outside it (`.claude/` yo- files and hooks, one block in `CLAUDE.md`, the entries in `.claude/settings.local.json`, and a few lines in `.git/info/exclude` and `.git/hooks/pre-commit`). `SPEC.md` and your product stay. `yo init --no-analyse` skips the reading; `yo init --update` migrates an old `work/` or `yo-work/` folder.

## Yo stays out of git
`.yo/` is a hidden folder that is never committed or pushed: `yo init` lists it in `.git/info/exclude` (per clone, never committed), adds a pre-commit guard that refuses a commit staging anything under `.yo/` (even after `git add -f`), untracks Yo files an older install committed (history is not rewritten), and keeps Yo's hooks in `.claude/settings.local.json` so a clone gets none. `/yo-approved` commits only `SPEC.md`. Before making a repository public, publish a fresh history (one commit of the current tree) so old commits never leave your machine. Because the command files under `.claude/` are outside git, a commit that untracks them deletes them in other checkouts; Yo keeps copies in `.yo/commands/` and restores any that are missing on the next prompt, after a ship or rollback, with `yo restore`, or on `yo init --update`. Open `.yo/` itself as the Obsidian vault, not the repo root: it holds a read-only mirror of `SPEC.md` (`yo init --link-spec` makes it a symlink instead).

`yo spec` (second terminal) shows the whole SPEC.md as it would be if the live proposal were approved, additions green and removals red, redrawn when anything changes; `yo spec --diff` shows only the changes. The hook also writes the same text to `.yo/PROPOSED.txt` for an editor pane. While Yo is on every reply carries the banner (the Stop hook checks the last message), and the hook records each command it answers in the thread.

The tool hook runs before every tool Claude uses: it checks file writes, allows no tools while Claude relays a hook answer, and refuses any Yo command Claude tries to start itself (the command files also carry `disable-model-invocation: true`). `/yo-park-it` takes an optional kind (default `spec`); a bare `/yo-park-it` parks the whole open thread and closes it, so the next `/yo` starts a new one. Claude names each new thread once, in its first reply, with two to four meaningful words (`yo name`); every `/yo` and `/yo-propose` reply starts with `Thread: <name>`, and the footer starts with it too. For `/yo`, `/yo-propose` and `/yo-build` the hook names up to eight related items (link neighbours and items whose titles share a word with your message), so Claude uses the wiki without having to go looking.
