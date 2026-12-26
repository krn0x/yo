# Yo: Graph-Driven Development for Claude Code

**We humans are bad at telling AI what we want, and AI is bad at guessing it.**

We ramble, and expect AI to make sense of it all and use each piece in the right place at the right time. It doesn't. It guesses, forgets and runs ahead. Soon nobody knows what was agreed, what changed or why, and tokens burn on old conversation. There are plenty of tools for this, all still evolving, but none that governs the whole journey from idea to experiment to a shipped change.

**Yo does.** It gives you and Claude a defined way to work together. Talk, propose, approve, experiment, build, ship: each is a command, and Claude can do only what that command allows. What you agree on lives in one file, `SPEC.md`, and Claude builds from it. A knowledge graph links what you discuss and do, so Claude can find it again and show where it came from. Yo even tells you when it's safe to `/clear`.

Ramble all you like. Nothing changes until you say so. Yo is built using Yo.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/before-after.svg">
  <img alt="Before Yo: a tangle of chat and guesswork. After Yo: audit, talk, propose, approve, build and ship, with side steps and a knowledge graph" src="docs/images/before-after-light.svg">
</picture>

## Install

You need Claude Code, git and Python 3. Git is required: `yo init` stops, before it changes anything, until the folder is inside a git repository, and says what to run (install git, or `git init`; Yo does neither for you), then run `yo init` again. A project inside a larger repository uses that repository.

```
git clone https://github.com/krn0x/yo.git && yo/install.sh   # once: puts `yo` on your PATH
cd your-project && yo init                                       # sets Yo up in a project
claude
```

Start `claude` here and say `/yo`.

## Your first `/yo`: an audit of your project

Bring any project, with or without a spec. On your first `/yo`, Claude reads the whole repository: code, tests, CI, documents, git history and its own memory of the project. Then it tells you, from a spec-driven point of view, where you stand:

- how the project works and how it got here
- where your intent is written down, and where it lives only in code or in your head
- every gap: built but not specified, specified but not built, or the two contradicting
- how you build, test and ship

It never picks a side or restructures your spec. You answer a few short questions, and `/yo-propose` drafts the first change: a new `SPEC.md` if you had none.

## From idea to a shipped change

```
/yo let's cache the search results

  "We tried that. The search-cache experiment halved load time but showed stale
   prices, and you rejected the proposal for it. Cache for one minute instead?"

/yo-propose     Claude drafts the change to SPEC.md, and you read it whole
/yo-approved    you approve it: only now does SPEC.md change
/yo-build       Claude builds it in its own folder and runs your tests
/yo-ship        merged and tagged: it is part of your work
```

*(An illustration; the wording is Claude's.)*

Ship is Yo's last step, and the status line shows its result as `Shipped C-n`. Whether a shipped change then runs somewhere is your project's own step, unless its spec lists a deploy command for Yo to run.

## The knowledge graph

Everything you discuss or do with Yo leaves a note, and Yo links the notes with `[[wikilinks]]`. Scripts write and link them as you work, with no model and nothing for you to maintain.

- **Threads:** your messages and Claude's replies.
- **Changes** (`C-n`): each proposal and its diff to `SPEC.md`, then its approval or rejection, build and ship.
- **Jobs** (`/yo-do`): what you asked, which files were written and which commands ran. A command is kept as typed, so keep passwords out of it.
- **Experiments:** what was tried and what it found.
- **Parked ideas**, and **knowledge notes** from the first audit.
- **`SPEC.md`**, which links to every change that shaped it.
- **Commands and paths:** a note for each command, and one for each change that lists its path from the first question to the ship.

Every command you type is also written as one plain-English line in a ledger, which you read with `yo log`. Each new thread links to the one before it, so the threads form a chain.

With each `/yo`, `/yo-propose` and `/yo-build`, Claude gets a short map of related notes: found by what you name and the words you use, followed two links out, each with how it ended. When a session starts, Claude also gets a short summary of where the last thread left off. When it needs more, `yo find <words>` prints five one-line cards. None of this adds tokens to an ordinary turn. Claude opens what matters, and names its source when you ask about the past. It matches words, not meaning, so it can miss things you describe differently.

Open `.yo/` as an [Obsidian](https://obsidian.md) vault to see the whole graph. It stays on your machine: `.yo/` is never committed.

## Why another SDD tool?

Most spec-driven development tools organize the documents that lead to code. **Yo governs the whole conversation:** a state machine where hooks limit what Claude can do at each step, a knowledge graph of what you discussed and did, with its source, and a word from Yo when it's safe to `/clear`.

## Commands

Inside Claude Code, every message starts with one of these:

| Command | What it does |
|---|---|
| `/yo <message>` | Talk it through. Claude reads, but changes nothing (its own memory works as usual, here and under every command). It is answered during a build or ship too, which stays as it is. |
| `/yo-propose [text]` | Claude drafts a change to the spec, from the talk so far or from your text: no `/yo` needed first. If the text leaves a real choice open, it asks instead. Its reply lists what it decided that you never discussed. Say it again to revise. It works at any time, also while Claude builds or ships. When a build waits for your answer, the proposal answers it, and the build keeps its work. |
| `/yo-rework <what and why>` | A better way to build what the spec already says, with no spec change. Claude may decline it, naming the spec line it would break. You approve it once with `/yo-approved`; the build touches only its scope and never `SPEC.md`. |
| `/yo-approved` | Applies it to `SPEC.md` (or, for a rework, queues it). Only you can do this. During a build it queues behind that build; while a ship is working it waits. |
| `/yo-rejected [reason]` | Turns the proposal down, and remembers why. Or throws away changes that are not shipped, build and spec, one at a time, newest first. A menu asks first; nothing goes before your last choice. |
| `/yo-build` | Builds the approved change in its own folder beside your project (`<project>-yo-trees`), leaving yours untouched, and tests it; results go to `<project>-yo-out`, which Yo never removes; read it with `git diff main...build/C-n`. `/yo-build fix: <defect>` fixes something that breaks the spec. If it stops on a question about the spec, answer with `/yo-propose` and `/yo-approved`, then `/yo-build` goes on where it was. |
| `/yo-ship` | Tests, merges, tags and tidies the build branch. If your main branch has moved, Claude merges it into the build and tests again first. A build that is ready can ship while the next one is being built. A ship that stops partway can be finished or taken back. `/yo-ship roll it back` returns to the previous version; after the first change shipped, Yo offers to undo it. |
| `/yo-try <text>` | Runs an experiment in its own folder beside the project (`<project>-yo-trees`), kept until you end it; results go to `<project>-yo-out`. |
| `/yo-do <what>` | A one-off job outside the project, also during a build or ship; Claude lists the actions first. |
| `/yo-park <text>` | Saves an idea for later. |
| `/yo-status` | Where things stand, as a table: what is going on, what waits for you, and the commands you can type for each. |
| `/yo-stop [what]` | Opens a menu of everything that is running, waiting or open, and stops what you pick, so you are never stuck. `/yo-stop now` stops everything at once, even when Claude does not answer. It undoes nothing: a stopped build stays waiting, and `/yo-build` goes on with it. |
| `/yo-exit` | Turns Yo off; `/yo` turns it back on. When something is going on it first asks whether to leave it or stop it; `/yo-exit now` does not ask, and leaves it. |

In a terminal: `yo init` (`--update` refreshes a project), `yo self-update`, `yo --version`, `yo show-proposal`, `yo gaps`, `yo history`, `yo log`, `yo find` and `yo uninstall`.

## Good to know

- **Tests gate shipping.** Yo does not ship while your tests fail.
- **Tests run in view.** When you approve a project's setup, Claude runs your tests right then, where you can watch them. Until they end you can talk with `/yo` and check `/yo-status`, but approving, building and shipping wait, and `/yo-stop` ends the run. A long run moves to the background after a minute and a half, and the status line shows it. Failures are recorded, not blocking: Yo still refuses to ship a build that fails.
- **Long runs.** When a build, ship, experiment or job waits on a run of hours (a back-test), Claude starts it in view, then declares it with `.yo/scripts/yo background "<label>" "<what it is>" <process id>`; the label is one or two words, at most 24 characters. While it runs the command is not waiting for you: the status line reads `Building C-n: <label>` (or `Trying <name>: <label>`) and `/yo-status` says what runs, in full, and since when. `/yo-stop` ends the run and everything it started, also later and from a new session. Yo sets no time limit. The same holds while a background worker of Claude does the build: the line reads `Building C-n` until the worker ends, and says `needs you` only when it ended with the build unfinished, or was lost with its session.
- **A way back from an update.** `yo init --update` first saves a copy of Yo's records and scripts in `.yo/backups/` (the last three are kept). `! .yo/scripts/yo undo-update` puts the last one back, and saves what was there. Your code and `SPEC.md` are not touched.
- **Stale setup notes.** When a file the setup was learned from changes, the status line says `Setup out of date`: say `/yo`. If the review finds nothing to change, Claude runs `.yo/scripts/yo refresh-sources` and it is done in one step: no proposal, no approval. `yo init` allows exactly that command in Claude Code's settings; if it is refused all the same, type `! .yo/scripts/yo refresh-sources`.
- **New topics.** You never repeat a message to start a new thread: when it is clearly about something else, Claude parks the old thread, opens a new one and says so. Say "same thread" to undo that.
- **A build that waits to ship.** Building again before you ship puts the waiting build's work into the new one first, so replacing it loses nothing.
- **Protect.** A `- Protect:` line in the spec lists what Yo must never touch. It is a tripwire, not a sandbox.
- **Setup notes stay current.** When a build changes a file the Build, test and ship setup was learned from, it checks that the commands still fit, and the ship records it, so you aren't asked to review the setup again. A file changed outside a build still asks for `/yo`.
- **Nothing sent silently, nothing lost.** A ship with no deploy step says nothing left your machine. A rollback keeps the script your deploy command runs. Builds can't remove Yo's block from `CLAUDE.md`, and `yo init --update` repairs a half-removed one without adding a second.
- **Inputs and outputs.** Builds and experiments work in folders beside your project (`<project>-yo-trees`) and write results to `<project>-yo-out`, which Yo never removes. To share data and results between them, list project-relative paths in `.yo/config.json`: `"inputs"` (read-only data; each build gets a link to the real folder), `"outputs"` (folders the work writes results to; each build gets its own) and `"disposable"` (names of caches that may go with a build's folder). All three are empty by default; `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.mypy_cache` and `.venv` are always disposable, and `"disposable"` adds to them. After a ship, `.yo/scripts/ship.sh tidy C-n` removes a build's folder when nothing valuable is left in it, and can be run again. An older project's worktrees move out of `.yo/` with `yo init --update`.
- **Phone.** For Claude Code Remote Control, set `"relay": true` in `.yo/config.json`.
- **Uninstall** removes Yo and keeps your code and spec text.

## Why call it yo?

It's two letters, and it's how you greet a friend. Say `/yo`, and Claude already knows what you've been talking about.

## License

[Apache 2.0](LICENSE). The full specification, which is also how Yo builds itself, is [SPEC.md](SPEC.md).

*Not related to [Yeoman](https://yeoman.io), whose command is also `yo`.*
