# Yo: Graph-Driven Development for Claude Code

**Your agent forgets why. Yo doesn't.**

Spec-driven development with a knowledge graph: every idea, decision, rejection and release is linked, and the related ones are handed back to Claude as you work.

## Why I built it

I was spending too much time rambling to Claude, wasting tokens and slipping my schedules. AI seems to be approaching superintelligence, a natural language interface lets me say anything whenever I want, and Claude always cooperates. It's very easy to get lost.

I tried OpenSpec and Spec Kit and found them too complex for my purposes. What I wanted was for Claude to do all the coding, and for my part to be agreeing with Claude on a `SPEC.md`.

At first I wrote my specs myself, with a lot of care. Then I realized it was time to have Claude write them for me, inside clear guardrails. That gave me the flow Yo has today.

I often forgot to `/clear`, and burned tokens carrying old conversation around. Now Yo tells me when it's safe to `/clear` and what that saves, and it picks up from where we left off. The knowledge graph helps a lot there. Claude has its own memory, but for me it doesn't work as well as Yo's graph.

For me, Yo is much simpler than OpenSpec or Spec Kit, and it works excellently. I wrote Yo using Yo! If it works for you too, that's great.

## How it goes

```
/yo let's cache the search results

  "We tried that. The search-cache experiment halved load time but showed stale
   prices, and you rejected the proposal for it. Cache for one minute instead?"

/yo-propose     Claude drafts the change to SPEC.md, and you read it whole
/yo-approved    you approve it: only now does SPEC.md change
/yo-build       Claude builds it on its own branch and runs your tests
/yo-ship        merged and tagged: it is part of your work
```

*(An illustration; the wording is Claude's.)* Talk, propose, approve, build, ship. Claude starts nothing you did not ask for, and every step joins the graph.

## The knowledge graph

Months later, Claude can still tell you why you said no. Your project's history is usually lost in closed chat windows. Yo keeps it as plain Markdown, written by hooks as you work, with nothing for you to maintain.

**Nodes**

- **Threads**: your messages and Claude's replies, word for word.
- **Changes** (`C-n`): each proposal, its diff to `SPEC.md`, why it was approved or rejected, how it was built and when it shipped.
- **Experiments**: what was tried, what it found, and where its code and data are.
- **Parked ideas**, and **knowledge notes** from the first scan of your project.
- **`SPEC.md`**, which links to every change that shaped it.

**Links** are `[[wikilinks]]`: a change to the conversation it came from, the spec to its changes, a fix or experiment to the items it names.

**Use.** On each `/yo`, `/yo-propose` and `/yo-build`, Yo gives Claude the names of up to eight related items, found by links and then by shared words. Claude opens the ones that matter. It is not a search by meaning. Rejections stay in: a "no" is a decision too.

**See it.** Open `.yo/` as an [Obsidian](https://obsidian.md) vault and look at the entire graph: your conversations, decisions, releases and spec, all linked. For me, that's a big bonus. The graph stays on your machine: `.yo/` is never committed, so people who clone your repo do not get it.

## Yo, OpenSpec and Spec Kit

| | [OpenSpec](https://github.com/Fission-AI/OpenSpec) | [Spec Kit](https://github.com/github/spec-kit) | Yo |
|---|---|---|---|
| Keeps | Proposal, spec changes, design and tasks for each change | Spec, plan and tasks, with extensions for bugs and idea assessment | One spec, plus conversations, decisions, releases and experiments |
| Records your conversations | Not described | Not described | Yes, word for word |
| Past history reaches the agent by itself | Not described | Not described | Yes, the related items |
| Works with | 30+ assistants | Many coding agents | Claude Code only |

Yo is deliberately simple: one spec, and no plan or task files to look after. OpenSpec and Spec Kit are good at turning intent into documents and code, and work with far more agents. Choose Yo when you want Claude to know *why* your project is the way it is. Yo also holds its rules with hooks (Claude's edits to `SPEC.md` are refused, and it cannot start a build or release on its own) and keeps every experiment.

## Why "yo"?

Two letters, easy to type: inside Claude Code you say `/yo`. And it is how you greet a friend. You say "yo!" to Claude, and it already knows what you have been talking about.

## Install

You need Claude Code, git and Python 3.

```
git clone https://github.com/krn0x/yo.git && yo/install.sh   # once: puts `yo` on your PATH
cd your-project && yo init                                       # sets Yo up in a project
claude
```

`yo init` only installs, and leaves Yo off. It ends with "Start `claude` here and say `/yo`." Your first `/yo` turns Yo on: Claude reads the repository and its history (never conversation transcripts), tells you how it understands your project, lists gaps between your spec and your code, and asks how you build, test and ship. It never decides which side of a gap is right. Then say `/yo-propose`.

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

In a terminal:

| Command | What it does |
|---|---|
| `yo init` | Sets Yo up in a project. |
| `yo init --update` | Refreshes Yo in a project. |
| `yo self-update` | Updates Yo itself. |
| `yo --version` | Which Yo you are running, and which the project has. |
| `yo show-proposal` | Shows the whole proposed `SPEC.md`. |
| `yo gaps` | Lists what the first scan found between spec and code. |
| `yo history` | Prints your threads and commands, with times. |
| `yo uninstall` | Leaves no trace of Yo but git history. |

## Good to know

- **Tests gate releases.** Your spec names the test command, and a deploy command if you want one. Yo does not ship while the tests fail.
- **Protect.** A `- Protect:` line in the spec lists folders and commands Yo must never touch. It is a tripwire, not a sandbox.
- **Phone.** With Claude Code Remote Control, set `"relay": true` in `.yo/config.json` to see Yo's answers.
- **Uninstall** takes out Yo's files, its parts of `SPEC.md` and `CLAUDE.md`, and its branches and tags. Your spec text and code stay, work found nowhere else is kept unless you say otherwise, and it offers to save your records first.

## License

[Apache 2.0](LICENSE). The full specification, which is also how Yo builds itself, is [SPEC.md](SPEC.md).

*Not related to [Yeoman](https://yeoman.io), whose command is also `yo`.*
