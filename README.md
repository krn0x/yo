# Yo

**A spec-driven way to build and ship anything with Claude Code, and a knowledge graph of how you and Claude did it.**

Yo is for anyone who wants to build and ship things in a spec-driven way: an app, a library, a tool, a site. You talk with Claude about what it should do, approve every change to `SPEC.md` yourself, and only then does Claude build and ship it. Each step of that work (every conversation, proposal, approval, rejection, build, release and experiment) becomes a node in a graph, linked to the steps that led to it. On every command, Yo hands Claude the part of that graph that bears on what you just said, so Claude reasons across everything you have done together, not only the current session.

Claude's memory is an unreviewed set of notes the model writes and consults at its own discretion; Yo adds a provenance-typed graph, written deterministically by hooks from the human's verbatim words and human-approved changes, versioned against one source of truth (`SPEC.md`), and injects each item's linked neighbours into the model's context on every command.

No wrapper: you keep using `claude`. Yo is hooks, eleven slash commands and one Python file (standard library only).

## What it looks like

```
/yo should the app remember the last search?     talk it through; Claude reads, writes nothing
/yo-propose                                      Claude drafts the change to SPEC.md; you read it whole
/yo-approved                                     you approve: SPEC.md changes, and only now
/yo-build                                        Claude builds it on its own branch and runs your tests
/yo-ship                                         tested, merged, tagged: it is now part of your work
```

Nothing happens that you did not type. Claude never edits `SPEC.md`, builds or releases on its own, and each step is kept, linked to the one before, so later Claude can see how you got here.

## Why Yo

Spec-driven tools already exist. [OpenSpec](https://github.com/Fission-AI/OpenSpec) gives each change a folder of proposal, spec deltas, design and tasks, and merges the deltas into the specs when you archive it. GitHub's [Spec Kit](https://github.com/github/spec-kit) gives your coding agent slash commands that take a feature description through a spec, a plan and a task list to working code. Both are good at turning intent into documents and code. Yo was built for what happens around them:

- **The conversation is the record.** Most of the reasoning behind what you build lives in the back-and-forth: the idea you dropped, the option you rejected and why, the experiment that changed your mind. Spec tools keep the documents that result; Yo keeps the conversation that produced them, word for word, and links it to the change it led to.
- **The record is used, not just kept.** A folder of past changes helps only if someone reads it. Yo's hooks find the related threads, decisions, rejections and experiments for each command and put them in front of Claude, so a proposal is made knowing what was tried before.
- **The rules are enforced by hooks, not by instructions.** In Yo, `SPEC.md` changes only when you type `/yo-approved`; Claude cannot write it, cannot start a build or release on its own, and its file writes are held to what the current command allows (shell writes are checked after each turn and flagged). Instructions in a prompt can be forgotten; a hook that refuses the write cannot.
- **Experiments are first-class.** Real projects run long trials (data pulls, benchmarks, model comparisons) whose code and results must survive. Yo keeps every experiment, names it by its outcome and lets you continue it.

As far as their documentation describes, neither tool records the conversations, links them into a graph or feeds that graph back to the model on each turn. That gap is why Yo exists. If you want a structured path from spec to code for an agent, they are excellent; if you want Claude to remember and reason over *how* what you build and ship came to be, try Yo.

## Install

```
git clone <the Yo repository> yo && yo/install.sh   # once: puts `yo` on your PATH
cd your-project && yo init                     # sets Yo up in a project
claude                                         # start Claude Code as usual
```

`yo init` only installs: it runs no model, reads none of your files and proposes nothing, leaves Yo off, and ends with "Start `claude` here and say `/yo`." Setup happens in Claude, where you see it. Your first `/yo` turns Yo on and starts a scan: Claude plans it, then reads the whole repository and its history (never conversation transcripts, and `CLAUDE.md` without Yo's own block), writes what it learns as notes in `.yo/known/`, and tells you in plain words how things work, how the project got here and what it is now. If you already have a `SPEC.md`, Claude maps it as it is and never restructures it. It lists the gaps between spec and code (spec ahead, code ahead or a contradiction) and asks which side is right; it never decides, and if the gaps are big it offers to start from the spec or from the code. Then it asks short questions in small batches, Build, then Test, then Ship, then the gaps ("none" is an answer). Until then the status line says `not set up: say /yo`, and `/yo-build` and `/yo-ship` say the same. Every finding goes in a gap register, which the status line counts until each item is queued as a proposal. When your answers are in, say `/yo-propose`: Claude drafts the first change as an ordinary proposal with nothing to build: the "Build, test and ship" section, plus only the changes your answers produced (or a first `SPEC.md` if there is none), and writes the evidence in `.yo/init-report.md`, not in your spec. `/yo-approved` takes it once no part says `Unknown.`, and runs your tests once in the background, so any test already failing is on record as known from the start.

Later, `yo self-update` updates Yo itself, and `yo init --update` refreshes it in a project and tells you when a new Claude Code session is needed. Yo has a version number: `yo --version` shows it, `/yo-status` shows the one installed in a project and says when your `yo` command has a newer one. A project that records none is from before 0.1.

The `yo` commands you type in a terminal are few:

| Command | What it does |
|---|---|
| `yo init` | Sets Yo up in the current project. It installs and nothing more. |
| `yo init --update` | Refreshes Yo's files in a project. |
| `yo self-update` | Updates Yo itself; then run `yo init --update` in each project. |
| `yo --version` | Which Yo you are running and from where; inside a project, also the version installed there. |
| `yo show-proposal` | Shows the whole proposed `SPEC.md`, so you approve the spec, not a diff (a large spec shows what changed first). |
| `yo gaps` | Lists what the first scan found between your spec and your code (spec ahead, code ahead, contradiction, follow-up) and where each item stands. It runs no model; it is a record of the last scan, with its date. |
| `yo history` | Prints entries from your threads and the command log, with times: `yo history --thread <name>` or `yo history --since "2026-12-12 09:00"`. It runs no model. |
| `yo uninstall` | Removes everything Yo added. Your `SPEC.md` and your code stay. |

Everything else you do inside Claude Code, with the commands below.

## How you work

Every message you send starts with one of eleven commands:

| Command | What it does |
|---|---|
| `/yo <message>` | Talk about the spec: ideas, questions, problems. Claude reads what it needs and writes nothing: no edits, no commands that change anything. |
| `/yo-propose` | Claude drafts one proposal from the conversation. Read the whole proposed `SPEC.md` with `yo show-proposal` (it is also kept in `.yo/PROPOSED-SPEC.md`, for an editor pane or Obsidian): you approve the spec, not a diff. Ask for a change and say `/yo-propose` again: while the proposal is not approved it is revised in place and keeps its number. |
| `/yo-approved` | Applies the proposal to `SPEC.md` and commits it. Only you can do this. A proposal that only rewords the spec, with nothing to build, is done right there. |
| `/yo-rejected [reason]` | Rejects the proposal; the conversation carries on. |
| `/yo-build` | Claude builds the approved change on its own branch, runs the tests and commits what it built there. Your own work is not changed yet; read it with `git diff main...build/C-n` if you want. `/yo-build fix: <defect>` fixes something that breaks the spec. |
| `/yo-ship` | Tests, merges and tags the built change, then tidies the finished build branch. `/yo-ship roll it back` returns to the previous version; if it was the first release there is nothing earlier, so Yo says so and offers to take the project back to before it, after you confirm. |
| `/yo-try <text>` | Starts an experiment in its own git worktree, or continues the open one. It stays open until you say it is done. |
| `/yo-do <what>` | A one-off job outside this project, such as installing Yo somewhere or setting up another folder. Claude lists the exact actions first, then does only those. It never touches this project; changes here go through `/yo-propose`. |
| `/yo-park-it <text>` | Notes an idea for later. With no text, parks the current conversation so you can start a new one. |
| `/yo-status` | Where things stand, including the Yo version installed here. |
| `/yo-exit` | Turns Yo off for ordinary Claude Code; `/yo` turns it back on. |

The loop: **talk** (`/yo`) → **propose** → **approve** → **build** → **ship**. Claude never starts a build, experiment or release on its own, and a message that doesn't start with a command is refused.

While a build, experiment or release runs, you can still use `/yo-status` and `/yo-park-it`. When Claude stops to ask you something, answer with the same command and a sentence, for example `/yo-ship go ahead`.

## What you see

- Right after `yo init`, the status line says `not set up: say /yo`. Your first `/yo` is the setup conversation; nothing is proposed until you say `/yo-propose`.
- Every Yo message starts with a small `yo` mark, with the text below it so it reads well on a phone.
- When you talk with `/yo`, each reply starts with `Thread: <name>`, and the status line shows the open conversation and what is waiting.
- Answers Yo gives itself (status, approvals, refusals) show at once, green for done and red for refused, without using a model turn.
- After `/yo-approved`, `/yo-ship` and a bare `/yo-park-it`, Yo tells you what a `/clear` would save, for example `/clear now saves ~31k tokens a message (65k → 34k); everything is in Yo.` Clearing is up to you; nothing is lost, because Yo keeps the conversation and the work. The line is left out when the saving is small.
- **Working from your phone** (Claude Code Remote Control)? Hook messages don't show there. Set `"relay": true` in `.yo/config.json` and Claude repeats each answer as an ordinary reply.

## The knowledge graph

Yo's records are plain Markdown files, and every one is a node:

- **Threads**: your conversations with Claude, word for word.
- **Changes** (`C-n`): each proposal, with its diff to `SPEC.md`, why it was approved or rejected, how it was built and when it shipped.
- **Experiments**: what was tried, what it found, and where its code and data are.
- **Parked ideas**, and **knowledge notes** from the first scan (marked unreviewed until you confirm them).
- **`SPEC.md`** itself, which ends with a list of every approved change.

The edges are `[[wikilinks]]` that Yo writes as the work happens: a change links to the thread it came from, `SPEC.md` links to every change that shaped it, and a fix or an experiment links to the items it names, such as the parked idea it came from. Nobody has to maintain them, because the hooks write them.

The graph is put to work on every `/yo`, `/yo-propose` and `/yo-build`: Yo picks up to eight related items (the current item's link neighbours, then anything whose title or outcome shares a word with your message) and gives Claude their names and titles. Claude opens the ones that matter. So when you say "let's retry the cache idea", Claude already knows there was a cache experiment, what it found, and that a similar proposal was rejected last month, and why. Rejected ideas stay visible on purpose: a rejection is a decision too.

Open `.yo/` as an [Obsidian](https://obsidian.md) vault to see it: the spec in the middle, its changes around it, and the conversations behind each one.

## Where things live

Everything Yo keeps is in a hidden `.yo/` folder that is never committed or pushed. Outside it, Yo adds only its command files and hooks under `.claude/`, one marked block in `CLAUDE.md`, and a few local git settings.

| In `.yo/` | What |
|---|---|
| `threads/` | Your conversations (threads), word for word |
| `changes/` | Every change, `C-n`, from proposal to release |
| `try/` | Experiments: each with its question, result and worktree, all kept |
| `park/` | Ideas parked for later |
| `known/` | Knowledge notes from the first scan, one per area, document and Claude memory |
| `INDEX.txt` | Everything, with status and links |

`.yo/` is the vault for the graph described above.

## Experiments

Experiments hold real work (long-running jobs, downloaded data, generated outputs), so Yo keeps all of them, with their code and results. An experiment stays open until you end it: every `/yo-try` message continues it, across sessions, and the status line shows `trying: <name>` so you always know. You never name one; Claude picks a short name, and when you start something that continues an old experiment, Claude resumes that one instead. You end it in words (`/yo-try done, it works` or `/yo-try stop, out of budget`), and its outcome goes into its title (for example `cache-warmup: halves cold-start time`). Its result has fixed sections: outcome, what was done, where things are, how to continue, cost and credentials needed, key numbers. An experiment runs alongside everything else, including builds and releases. Experiment code is never merged directly; to adopt a result, talk it through with `/yo` and propose it.

## Releasing

Your spec's "Build, test and ship" section names the test command (`- Test: `your test command``) and, only if you want one, a deploy step (`- Deploy (outward): `command``). Yo turns these into scripts. Shipping refuses to go ahead without tests, or if the main branch moved since the build started, so what ships is what was tested. When tests fail, builds and shipping name the failures that were already there at setup as known. If the test command itself could not run (a tool it needs is missing), Yo says so and why, and records no failures. A spec that still has the older "Build and release" section keeps working until you next say `/yo`, when Claude proposes the new form.

## Safety

- While Yo is on, Claude can't write outside your project (except its own memory and plans folders), except under `/yo-do`, which works only outside it and lists every place it writes before acting.
- `/yo` is read-only: the hook blocks every file write and every shell command that isn't a plain read (`cat`, `grep`, `ls`, `git log`, `git remote -v`, `git tag -l` and the like).
- A `- Protect:` line in "Build, test and ship" lists folders and commands Yo must never touch, for example `/srv/app-live, systemctl, rsync`. It holds even while Yo is off. It is a tripwire, not a sandbox: a script can still reach a protected place without naming it.
- In the setup conversation, Claude proposes the branch your documents say work happens on as Yo's main branch, never the one that is live, and renames no branch. If the project is a clone of another folder on your machine, that original is protected too, and when anything is protected Claude recommends Claude Code's `/sandbox`.

## Remove it

`yo uninstall` removes everything Yo added. Your `SPEC.md` and your code stay.

## More

- [SPEC.md](SPEC.md): the full specification, which is also how Yo itself is built.
