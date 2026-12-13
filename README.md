# Yo: Graph-Driven Development for Claude Code

**We humans are bad at telling AI what we want, and AI is bad at guessing it.**

We ramble, and expect AI to make sense of it all and use each piece in the right place at the right time. It doesn't. It guesses, forgets and runs ahead. Soon nobody knows what was agreed, what changed or why, and tokens burn on old conversation. There are plenty of tools for this, all still evolving, but none that governs the whole journey from idea to experiment to release.

**Yo does.** It gives you and Claude a defined way to work together. Talk, propose, approve, experiment, build, ship: each is a command, and Claude can do only what that command allows. What you agree on lives in one file, `SPEC.md`, and Claude builds from it. A knowledge graph links every idea, decision and experiment and brings back the right ones when they matter, which Claude's own memory doesn't do well enough. Yo even tells you when it's safe to `/clear`.

Ramble all you like. Nothing changes until you say so. Yo is built using Yo.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/before-after.svg">
  <img alt="Before Yo: a tangle of chat and guesswork. After Yo: audit, talk, propose, approve, build and ship, with side steps and a knowledge graph" src="docs/images/before-after-light.svg">
</picture>

## Install

You need Claude Code, git and Python 3.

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

## From idea to release

```
/yo let's cache the search results

  "We tried that. The search-cache experiment halved load time but showed stale
   prices, and you rejected the proposal for it. Cache for one minute instead?"

/yo-propose     Claude drafts the change to SPEC.md, and you read it whole
/yo-approved    you approve it: only now does SPEC.md change
/yo-build       Claude builds it on its own branch and runs your tests
/yo-ship        merged and tagged: it is part of your work
```

*(An illustration; the wording is Claude's.)*

## The knowledge graph

Every step above leaves a record. Yo links those records into a knowledge graph, so when a subject comes up again, Claude gets what you decided and why, including what you turned down. Hooks write it in plain Markdown as you work, with nothing for you to maintain.

- **Threads:** your messages and Claude's replies, word for word.
- **Changes** (`C-n`): each proposal, its diff to `SPEC.md`, why it was approved or rejected, and when it shipped.
- **Experiments:** what was tried, what it found, and where its code and data are.
- **Parked ideas**, and **knowledge notes** from the first audit.
- **`SPEC.md`**, which links to every change that shaped it.

These are joined by `[[wikilinks]]`. On each `/yo`, `/yo-propose` and `/yo-build`, Yo gives Claude the names of up to eight related items, found by links and then by shared words. It is not a search by meaning.

Open `.yo/` as an [Obsidian](https://obsidian.md) vault to see the entire graph. It stays on your machine: `.yo/` is never committed.

## Why another SDD tool?

Most spec-driven development tools organize the documents that lead to code. **Yo governs the whole conversation:** a state machine where hooks limit what Claude can do at each step, a knowledge graph that brings back every decision that matters, and a word from Yo when it's safe to `/clear`.

## Commands

Inside Claude Code, every message starts with one of these:

| Command | What it does |
|---|---|
| `/yo <message>` | Talk it through. Claude reads, but changes nothing. |
| `/yo-propose` | Claude drafts a change to the spec. Say it again to revise. |
| `/yo-approved` | Applies it to `SPEC.md`. Only you can do this. |
| `/yo-rejected [reason]` | Turns it down, and remembers why. |
| `/yo-build` | Builds the approved change on its own branch and tests it; read it with `git diff main...build/C-n`. `/yo-build fix: <defect>` fixes something that breaks the spec. |
| `/yo-ship` | Tests, merges, tags and tidies the build branch. `/yo-ship roll it back` returns to the previous version; after a first release, Yo offers to undo it. |
| `/yo-try <text>` | Runs an experiment in its own worktree, kept until you end it. |
| `/yo-do <what>` | A one-off job outside the project; Claude lists the actions first. |
| `/yo-park-it <text>` | Saves an idea for later; with no text, parks the conversation. |
| `/yo-status` | Where things stand. |
| `/yo-exit` | Turns Yo off; `/yo` turns it back on. |

In a terminal: `yo init` (`--update` refreshes a project), `yo self-update`, `yo --version`, `yo show-proposal`, `yo gaps`, `yo history` and `yo uninstall`.

## Good to know

- **Tests gate releases.** Yo does not ship while your tests fail.
- **Protect.** A `- Protect:` line in the spec lists what Yo must never touch. It is a tripwire, not a sandbox.
- **Phone.** For Claude Code Remote Control, set `"relay": true` in `.yo/config.json`.
- **Uninstall** removes Yo and keeps your code and spec text.

## Why call it yo?

It's two letters, and it's how you greet a friend. Say `/yo`, and Claude already knows what you've been talking about.

## License

[Apache 2.0](LICENSE). The full specification, which is also how Yo builds itself, is [SPEC.md](SPEC.md).

*Not related to [Yeoman](https://yeoman.io), whose command is also `yo`.*
