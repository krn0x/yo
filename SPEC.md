# Yo: working with Claude on a product

Status: implemented in `bin/yo` + `template/` (see README). Decisions: one number per change (`C-n`) and nothing else numbered, commands that take no numbers, `/yo` for conversation and commands prefixed `yo-` for the rest, wikilinks between all files. Applies to any project that has a `SPEC.md` as its source of intent.

## 1. Purpose

Make it unambiguous, at every moment, what the human is doing with Claude, and make it impossible for work to leak between kinds of activity. Keep the cost of conversation low and keep a complete, locally readable record of everything.

What Yo adds to Claude, in one sentence (the README gives it right after its opening): Claude's memory is an unreviewed set of notes the model writes and consults at its own discretion; Yo adds a provenance-typed graph, written deterministically by hooks from the human's verbatim words and human-approved changes, versioned against one source of truth (`SPEC.md`), and injects each item's linked neighbours into the model's context on every command. Yo is about the spec: the conversation is always about what the product should do, and building and shipping exist only to make the product match it.

The README is for someone deciding whether to download Yo and learning to use it. It covers only the current commands and what works today, with no history, retired names or internal detail, and never mentions the projects Yo was first used on. It opens by saying that Yo is a spec-driven way for anyone to build and ship anything with Claude Code, and a knowledge graph of how the human and Claude did it, which Claude is handed on every command. It has a **Why Yo** section, which describes OpenSpec (a folder per change of proposal, spec deltas, design and tasks, merged into the specs on archive) and GitHub's Spec Kit (slash commands that take the coding agent from a feature description through a spec, a plan and a task list to working code), says both are good at turning intent into documents and code, and says why Yo exists alongside them: the conversation is the record, the record is used on every turn, the rules are enforced by hooks, and experiments are first-class. It also has a **The knowledge graph** section covering its nodes, its links and how they are used. Claims about other tools are checked against their own documentation before release.

## 2. Principles

1. Every human message starts with exactly one command. Nothing else is accepted, except while Yo is off (section 6). This is not relaxed to make Yo easier: a message without a command is refused, always.
2. `SPEC.md` is the only source of intent. It changes only through `/yo-approved` applied to a diff the human has been shown.
3. Claude never starts a build, experiment, or release on its own.
4. Every thread ends with a recorded outcome: "spec changed" or "no change". A thread closes by itself; there is no command to close one.
5. Every artifact is stored as a file and traceable to its origin. A change has one number for its whole life; everything else is named by its title. The human never has to type a number.
6. State lives in files, not in the conversation. A session can be cleared at any time.
7. Enforcement is mechanical (hooks), not behavioural (instructions), wherever possible.
8. Every action Claude takes on the world must also be doable by a human without Claude.

## 3. Artifacts

| Artifact | What it is | Changed by |
|---|---|---|
| Spec (`SPEC.md`) | How the product should behave | `/yo-approved` only |
| Product (code, tests, config) | The implementation | `/yo-build` only |
| Deployment | The running system, reports, release package | `/yo-ship` only (and scheduled jobs) |
| Experiment | A trial of an idea, kept with its code and outputs, and continuable | `/yo-try` only |
| Work records | Changes, threads, experiments, parked items | The command that creates them |
| Seeded notes (`.yo/known/`) | What the project already knew before Yo: one note per document and per Claude memory, marked unreviewed | `yo init` and `yo init --update` only |

Order of dependence: spec, then product, then deployment. Experiments and discussion never change these directly.

## 4. Repository layout

```
SPEC.md                              # the one file the human builds with Yo; it also holds the Build and release section (section 15)
src/ tests/ ...                      # the project's own product; only /yo-build writes here
.yo/                             # everything else Yo adds, a hidden folder kept out of git on this machine; delete it to remove Yo (see Uninstall)
  SPEC.md                            # a read-only mirror of the repo's SPEC.md, hook-managed, so the folder is a complete Obsidian vault (section 10)
  scripts/yo, ship.sh, test.sh, deploy.sh   # Yo's own scripts; test.sh and deploy.sh are generated from the Build and release section
  RUNBOOK.md                         # every ship step, so a human can ship without Claude
  UNINSTALL.txt                      # the list of footprints outside .yo/ and how to undo each
  rules.md                           # the rules Claude follows; CLAUDE.md only points here
  INDEX.txt                          # generated by script: every item, status, date; plain text so Obsidian's graph ignores it
  state.json                         # counters and pending queues (hook-managed)
  HISTORY.txt                        # everything said in the session chat while Yo is on, append-only (hook-managed)
  PROPOSED.txt                       # the full SPEC.md as it would be if the live proposal were approved (hook-managed)
  log.tsv                            # one line per command (hook-managed)
  changes/C-012.md                   # one change: intent, diff against SPEC.md, status, build record, ship record
  threads/pricing/        # pricing.md (thread), code/ (throwaway scratch, e.g. pricing-SPEC.txt)
  qna/QNA-003.md                     # history only: a question and its answer from the retired /yo-tell-me
  try/cache/              # cache.md (brief), -result.md, tree/ (git worktree)
  park/dark-mode.md       # one small file per parked item
  archive/                # old material; never read unless asked (inside .yo/, so not a footprint)
```

Every item's main file is named by its ID (a change) or its title (anything else), so `[[C-012]]` and `[[pricing]]` resolve in Obsidian and in `.yo/scripts/yo`. Headers are `key: value` lines between `---`; origins are wikilinks, quoted so Obsidian reads them as links (`from: "[[pricing]]"`). No two Markdown files in the repository share a name (a scratch copy of the spec is `<thread>-SPEC.txt`, plain text so it is not a node in the wiki graph, and the files the tool copies into other projects keep distinct names), so every wikilink resolves to one file and every file is one node in the graph. The index is `INDEX.txt`, not Markdown, so it is not a node in the wiki graph and does not link to every item; it lists items as `[[name]]` text, readable in a terminal or editor. Files stay small, one purpose, linked.

Claude Code requires footprints outside `.yo/`: command files under `.claude/` (every file `yo-` prefixed), the hook entries, deny rules and status line in `.claude/settings.local.json` (not the shared `settings.json`, so nobody who clones the repo gets hooks that point at a missing script), one block in `CLAUDE.md` between `<!-- yo:begin -->` and `<!-- yo:end -->` that points to `.yo/rules.md` (in a git repository `yo init` commits that file alone on the checked-out branch, `yo: add the Yo block to CLAUDE.md`, only when `CLAUDE.md` had no uncommitted changes before init; otherwise it commits nothing and says the human must commit the block, so the ship script's clean-tree check never trips on Yo's own edit and never sweeps in the human's), and a few lines Yo adds to the repository's local git configuration (below). Nothing else outside `.yo/` and `SPEC.md` is ever written by Yo itself; code that `/yo-build` writes is the project's product and stays if Yo is removed.

Git: Yo's files are never committed or pushed. `yo init` lists `/.yo/` and the `yo-` files under `.claude/` in `.git/info/exclude` (per clone, never committed), writes a `pre-commit` hook in the repository's git hooks folder that refuses, with a plain message, any commit that stages a path under `.yo/` (so even `git add -f` is caught), and, in a project that already tracks Yo files, runs `git rm -r --cached` on them so they stop being tracked from now on; it does not rewrite history. `yo init` prints where Yo's files are, that they are kept out of git on this machine only, and that `SPEC.md` is the only Yo file in the repository. Another clone does not inherit these lines: `yo init` there sets them again. `/yo-approved` commits only `SPEC.md`; the ship script commits no Yo state, so the tree it leaves clean is the tracked tree. Before a repository is made public, its history may still hold Yo files, commit messages with session links, and an author email: the safe way is to publish a fresh history (one new commit of the current tree, pushed alone), which keeps the old history on the human's machine only.
The main branch is the one `yo init` finds: `main`, else `master`, else the branch checked out at init. It is stored as `main` in `.yo/config.json`, which the human may change, and the ship script uses it. If that branch does not exist, `/yo-ship` is refused before anything runs, saying which branch is missing. The main branch's code is always what is live; builds happen on branches `build/C-n`, created from the main branch; when the checked-out branch is another, `/yo-build` says so. `/yo-approved` commits `SPEC.md` on the branch checked out; when that is not the main branch it says so in its reply.

## 5. Names

A change is the one thing that is numbered. It carries one number, `C-n`, from the proposal to the release. Titles are kept whole, never cut, in the change file and in its Approvals line.

| Kind | Name | Statuses |
|---|---|---|
| Change | `C-012` | Proposed, approved, rejected, withdrawn, superseded, built, failed, live, retired, rolled back |
| Thread (`/yo`) | `pricing` | Open, closed |
| Question and answer (history) | `QNA-003` | Closed |
| Experiment (`/yo-try`) | `rokade-transcripts` | Open, concluded, stopped |
| Parked item (`/yo-park-it`) | `dark-mode` | Open, promoted, dropped |

- A change moves through its statuses in one file: `proposed`, then `approved` (a proposal that is `rejected`, `withdrawn` or `superseded` stops there), then `built` or `failed`, then `live`. It is `retired` when a newer change replaces it as live, and `rolled back` when it was reverted. A failed build is retried under the same number. A defect fix is a change with no proposal: it starts `approved`.
- The release tag is the change's number: `C-012` is both the change and the version.
- A name is two to five words of the title, in lower case with hyphens, chosen by the script (`pricing`, `dark-mode`). A thread's name says what it is about: the hook gives it a first name from the human's message, and in its first reply in a new thread Claude renames it once, two to four meaningful words (`trading-clone-setup`, not `how-do-i-set-up`), with `.yo/scripts/yo name <thread> <new-name>`; the script renames the folder and files and rewrites every link to it. A thread is renamed only in the turn that opened it. When its title was only a placeholder (a bare `/yo` gives `thread-5`), the rename makes the new name its title. The date is in the file's `date:` header, not in the name, and the index sorts by it. A name must be unique among all Markdown files, so a clash gets `-2` (`pricing-2`); that includes names Obsidian would treat as the same note, such as `spec`, `runbook`, `readme` or `index`, which also get `-2`.
- Numbers and names are assigned by a script or hook from `state.json`. Claude never assigns them.
- Each file's header records its origin: a change `from: "[[<thread>]]"`; a parked item `promoted to: "[[<experiment>]]"`.
- The human types no number or name. Commands act on what is pending (section 7), and Claude names things in words ("the proposal", "the candidate") in chat, and names a thread, change or experiment by its name (`Thread: <name>`, `C-n`), never by its file path.

## 6. Commands

Every command is addressed to Claude. Built-in commands (`/clear`, `/help`, `/model`) pass through unchanged. The `yo-` prefix keeps these names from clashing with Claude Code's own commands, which has a `/ship` of its own.

| Command                         | Precondition                          | Claude does                                                                             | Claude writes                                               | Ends in                                                                  |
| ------------------------------- | ------------------------------------- | --------------------------------------------------------------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------ |
| `/yo`                | None                                  | Discusses; reads freely; may prototype in scratch; when Yo is off, the hook turns it on first | The thread folder                                           | Open until an approval, or until `/yo-build`, `/yo-try` or `/yo-ship` starts |
| `/yo-propose [notes]`           | An open thread                        | Drafts one proposal from the thread                                                     | `C-n.md`, the thread folder                                 | Live proposal; the thread stays open                                     |
| `/yo-rejected [reason]`         | A live proposal                       | Nothing: the hook rejects it and stores the reason                                      | The change's status                                         | Proposal slot empty; the thread stays open                               |
| `/yo-approved`                  | A live proposal                       | Nothing: the hook applies exactly that diff to `SPEC.md` and commits                    | Nothing (the hook writes `SPEC.md` and the change's status) | Delta added to the to-build queue; asks whether to `/yo-build`           |
| `/yo-build [fix: …]`            | An approved change, or a named defect | Restates what it will build, then builds and tests unattended                           | Product on branch `build/C-n`, build record in `C-n.md`     | Candidate pending                                                        |
| `/yo-try <anything>` | None                                  | Continues the open experiment, or (none open) continues a past one or starts a new one, as Claude reads the message; works in its own worktree | The experiment folder                                       | Open until the human ends it; result reported   |
| `/yo-ship [anything to say]`    | A tested candidate                    | States what ships (spec delta since last release); runs ship scripts; merges; tags      | Ship record in `C-n.md`, tags, deploy outputs               | Candidate cleared; version live                                          |
| `/yo-park-it [kind:] …`         | None                                  | Appends the text verbatim                                                               | The parked item's file                                      | Nothing                                                                  |
| `/yo-status`                    | None                                  | Nothing: the hook prints the state                                                      | Nothing                                                     | State shown; always legal                                                |
| `/yo-exit`                      | None                                  | Nothing: the hook turns Yo off and clears a command left as running                     | `state.json`, `log.tsv`                                     | Off, until `/yo`                                                      |

Rules per command:

- **`/yo`.** While Yo is off, `/yo` is the one command that turns it back on (see `/yo-exit` below); there is no separate `/yo-enter`. A message continues the open thread; at most one thread is open. A thread closes by itself, so the human never has to: approving a proposal closes the thread it came from, with the outcome `spec changed [[C-n]]`; starting `/yo-build`, `/yo-ship` or a new experiment closes any open thread with the outcome `no change, moved on`; and a bare `/yo-park-it` closes it with the outcome `parked`, so the next `/yo` starts a new thread. The next `/yo` then opens a new thread. `/yo` is discussion only: Claude never writes a proposal there. There is no command to close a thread, and no long name for `/yo`. Chat shows only a pointer and a one-line summary.
- **`/yo-propose`.** Claude drafts a proposal from the open thread, using any notes given with the command. The proposal is a new change, `C-n`. At most one proposal is live. A new proposal withdraws the previous one (its change is `withdrawn`). A proposal may contain any number of changes; nothing checks how many. A proposal is a file containing the intent in one line and a unified diff against `SPEC.md`. Chat shows only a pointer and a one-line summary.
- **`/yo-rejected`.** The hook marks the live proposal `rejected`, stores the reason verbatim in the proposal file, and empties the proposal slot. The thread stays open, so the proposal can be revised and proposed again. It applies to proposals only: a build candidate is replaced by the next build. A bare `/yo-rejected` is accepted only if a proposal is live.
- **Questions.** There is no command for a single question: ask it with `/yo`. A thread that ends with no spec change closes by itself when the next build, try or ship starts. Question-and-answer files from the retired `/yo-tell-me` stay as history in `.yo/qna/`, one file each, named `QNA-n`, the answer under `## Answer`; nothing new is written there.
- **`/yo-approved`.** Takes no argument: it applies the one live proposal, and is refused if none is live. A withdrawn or superseded proposal cannot be approved. Approving applies the whole proposal. The hook shows the commit and diff stat.
- **`/yo-build`.** Takes no number. With no text it builds the oldest approved change that is not yet built; `/yo-build fix: <defect>` builds a defect and creates a change for it. Input is either an approved change or a defect. For a defect Claude must cite the spec clause the product violates; if no clause exists, it is a spec gap and goes to `/yo`: Claude runs the script step `.yo/scripts/yo spec-gap <C>` (only for a `fix:` build; the human types nothing new), which marks the fix `spec gap`, takes it out of the to-build queue, ends the build without building, and Claude's reply tells the human to start with `/yo`. A fix that failed for any other reason stays queued so it can be retried, and the next `/yo-build` names it as what it is, "the defect fix C-n (retry after a failed build)", never as an approved change. `/yo-status` lists each queued item as a change or a fix. If the spec is ambiguous, Claude stops and asks; the answer goes through `/yo` and `/yo-approved`. The next version is defined as: `SPEC.md` now compared with `SPEC.md` at the last release tag. Build follows the Build and release section of `SPEC.md` (section 15): the commands it names are the ones Claude runs to build and test.
- **`/yo-try`.** Default budget is `try_budget` in `.yo/config.json` and may be overridden in the command. Claude may ask the human for steps only the human can do (a login, a manual check); the human answers by typing `/yo-try` again with a sentence. Experiment code is never merged; adopting what an experiment found goes through `/yo`, `/yo-propose`, `/yo-approved` and `/yo-build`. Experiments are kept, never thrown away, because they hold real work (long backtests, downloaded and transcribed data) that Claude must be able to find and continue:
  - **Kept.** An experiment's folder `.yo/try/<name>/`, its worktree `.yo/try/<name>/tree` and everything in them (code, outputs, data) are kept when the experiment finishes, stops or dies. Neither Claude nor Yo ever removes them; only the human removes a worktree (`git worktree remove`).
  - **Open until the human ends it.** An experiment lasts any number of messages and sessions. At most one experiment is open at a time. While one is open, every `/yo-try <text>` continues it, whatever the text says; the human never names it. It stays open across new sessions and across `/yo-exit`. Claude never ends an experiment on its own: when the budget or the kill criterion is reached, Claude says so and asks the human.
  - **Ended in words.** The human ends the open experiment with `/yo-try` and a sentence, in any wording: "done, it works" finishes it, "stop, credits ran out" stops it. Claude reads the intent and runs `.yo/scripts/yo finish <name> --outcome "<one line>"` (status `concluded`, title `<name>: <outcome>`, for example `rokade-transcripts: 212 videos transcribed with Sarvam; local whisper too slow`) or `.yo/scripts/yo stop <name> --reason "<why>"` (status `stopped`, title gets `(stopped: <reason>)`), and repeats back the outcome line it recorded. A `/yo-try` that plainly asks for something unrelated while one is open makes Claude ask whether to end the open experiment first, and do nothing else.
  - **Started or resumed by Claude, named by Claude.** With no experiment open, the hook creates nothing up front: Claude reads the message and either resumes a past experiment the related items point to (`.yo/scripts/yo try-resume <name>`: same folder and worktree, open again, a new budget, its new findings appended to the same result file under a dated heading) or starts a new one with a meaningful name of two to four words it chooses (`.yo/scripts/yo try-new <name> "<title>"`). The human never names an experiment. The name never changes, because git records the worktree by its path.
  - **Shown.** While an experiment is open the status line and the reply footer both show `trying: <name>`, in lower case, in the places section 8 gives; with none open they have no `trying:` part, so the human always knows whether `/yo-try` continues something.
  - **Alongside other work.** An open experiment does not block anything: `/yo` discussion, `/yo-propose`, `/yo-approved`, `/yo-build` and `/yo-ship` all work while it is open, because an experiment never touches `SPEC.md`, the main branch or a build branch. Each message's command says which work it is for.
  - **A result file that can be picked up cold.** `<name>-result.md` has these sections: Outcome (one line), What was done, Where things are (paths to the code, outputs and data), How to continue or re-run (commands), Cost and credentials needed (names of keys or accounts only, never their values), Key numbers. Adoption goes through `/yo`, `/yo-approved`, then `/yo-build`.
- **`/yo-ship`.** Takes no number: it ships the one candidate. A stale build cannot go out, because a newer build replaces the candidate, and Claude states which change ships (and its spec delta) before running the script. Any sentence after `/yo-ship` is read by Claude, which does what it says: ship the candidate, go on with a waiting release, change course, or roll back to the previous version (`rollback` is just a sentence, not a keyword). Claude says in one line what it understood, and before an outward step it cannot undo (a release or a rollback) it asks the human to confirm. If a sentence is unclear it asks one question and does nothing. All state changes go through scripts that check their own preconditions: `ship.sh` still refuses when nothing is live or no candidate exists. Ship follows the release lines of that section and states each outward step (publish, deploy, tag) before running it. All steps are scripts documented in `.yo/RUNBOOK.md`, so a human can ship without Claude. The ship script commits its own state changes (`work: C-n live`) after tagging, so the tree is clean when it ends; the tag stays on the merge commit.
- **`/yo-park-it`.** Notes something for later (with text, without disturbing the open thread or a running command), mechanically and verbatim. Kinds are `spec` (an idea for a spec change), `try` (an experiment idea), `defect` (product does not match spec); with no kind the item is `spec`. A bare `/yo-park-it` while a thread is open parks the whole thread: a parked item titled with the thread's name and linked to it (`from: [[thread]]`), and the thread closes with the outcome `parked`. The thread file is kept as it is; promoting the parked item (`/yo <its name>`) opens a new thread linked to it, and related items list both. A bare `/yo-park-it` with no thread open is refused: there is nothing to park. The reply names what was parked and as which kind. The parking lot is never read unless the human asks. A parked item can be promoted by giving its title or name: `/yo-try dark mode`, `/yo dark mode`, `/yo-build fix: dark mode`.
- **Running commands.** While `/yo-build` or `/yo-ship` runs, only `/yo-park-it`, `/yo-status` and `/yo-try` (an experiment runs alongside, see `/yo-try`) are accepted. When Claude's turn ends without the command finished, the command is waiting for the human; the human continues it by typing the same command again with a sentence (`/yo-ship go ahead but skip the tests`), which the hook stores verbatim in the change or experiment file and Claude reads. Stopping is a sentence too ("stop", "never mind"): Claude runs a script that marks a build `failed` and clears the command (an experiment ends as described under `/yo-try`), and says what it left as it was; it never undoes work already done. A command left as running after a crash is cleared by `/yo-exit` (below). There are no `reply:`, `abort` or `rollback` keywords, and Claude's turn itself is stopped with Esc in Claude Code, which Yo cannot do for it. A refusal, `/yo-status` and the status line say what to type ("waiting: say /yo-ship again with your answer, or tell it to stop").
- **`/yo-status`.** The hook prints the open thread, the live proposal, the to-build queue, the candidate, the live version, whether Yo is off, and any audit warning. The hook decides; Claude only repeats it (section 8, Relayed replies). Always legal, also while a command runs.
- **Status line.** The line above the input shows `yo │ <mode> │ ...`. While `/yo` runs the mode reads `talking` (never `yo` twice); while another command runs it shows that command's name and change number, and `(waiting for you)` when it has asked a question. When nothing runs it reads `idle` with what is waiting, then the live change. When Yo is off it reads `OFF`.
- **Old names.** The commands before the rename (`/talk-to-me`, `/tell-me`, `/approved`, `/build`, `/try`, `/ship-it`, `/park`, `/clauder-exit`, `/clauder-enter`) and the retired `/yo-talk-to-me`, `/yo-tell-me` and `/yo-enter` are not accepted. The hook answers each with a `✗` that names the command to use (`/yo-talk-to-me`, `/yo-tell-me` and `/yo-enter` answer "use /yo").
- **Welcome.** When `/yo` turns Yo on, and in the first reply of a session in which Yo is on, the hook gives Claude these three lines, and Claude begins its reply with them, inside the banner, word for word:
  `Yo is on: you shape SPEC.md with Claude, and Claude builds and ships from it.`
  `Talk with /yo. When an idea is ready, /yo-propose drafts it and /yo-approved puts it in SPEC.md.`
  `/yo-build makes it, /yo-ship releases it. /yo-status shows where you are; /yo-exit turns Yo off.`
  Once per session. The path the human learns is that one line: `/yo`, `/yo-propose`, `/yo-approved`, `/yo-build`, `/yo-ship`; the other commands are mentioned only when they apply.
- **Who answers.** When asked who it is, Claude answers: it is Claude, the model in this Claude Code session, working under Yo, the spec-driven workflow the human turned on; Yo is the hooks, scripts and rules around it, and it answers inside them. Yo is not a separate AI, and Claude never claims it is. While Yo is off the same question gets the same answer without the banner and with a note that `/yo` turns Yo on.
- **Plain words.** What the human reads (hook messages, the footer, `/yo-status`, the status line, Claude's replies) uses plain words, not Yo's internal ones: "ready to ship" (not candidate), "the live version" or "live" (not tag or release tag), "approved, ready to build" (not queue or to_build), "the proposal" (waiting for approval), "files this command may not change" (not allowlist), "the version before it" (not rollback target). Branches, worktrees, tags and hashes are named only when something fails and the human must act on them. File paths and change numbers stay as they are. `state.json`, the log and the scripts keep their internal names.
- **`/yo-exit`.** The hook turns Yo off itself; Claude repeats the confirmation in plain text. While off, any message goes to Claude unchanged, the hook blocks no write except one naming a `protect` entry (section 8: protect holds while Yo is off), and only the exit line and the `/yo` that turns Yo on are written to `log.tsv`. The permission rules still protect `state.json`, `.claude/` and `.yo/scripts/yo`. At exit the hook stores a hash of `SPEC.md`; when the human types `/yo` while Yo is off, the hook turns Yo on, tells Claude that Yo was off and whether the spec changed meanwhile, and the turn goes on as an ordinary `/yo`: Claude says so in its reply, and that change goes through `/yo` and `/yo-propose` or is reverted. `/yo` while Yo is on does nothing extra. Off lives in `state.json`, so it survives `/clear` and new sessions. The status line and `/yo-status` show OFF. Claude still knows Yo while it is off: the `CLAUDE.md` block, which is loaded either way, says in one sentence what Yo is and that `/yo` turns it on, and tells Claude, while off, to answer questions about Yo plainly from `SPEC.md` and `.yo/rules.md` and to draw no banner mark. The hook adds nothing to a message while Yo is off.

## 7. State machine

The whole flow at a glance. Every arrow is a command the human types; the hook checks each one before Claude sees it.

```mermaid
flowchart TB
    H([Human message]) --> K{Hook:<br/>starts with a<br/>legal command?}
    K -- no --> X[Blocked with a<br/>plain-language reply]
    K -- yes --> T["/yo<br/>thread"]
    T -- /yo-propose --> P["Proposal<br/>C-n"]
    P -- /yo-approved --> S[("SPEC.md<br/>updated")]
    P -- /yo-rejected --> T
    S -- /yo-build --> C["Candidate<br/>C-n, tests pass"]
    C -- /yo-ship --> L(["Live<br/>C-n = version"])
```

State is three queues, held in `state.json`:

```
/yo → thread —/yo-propose→ PROPOSAL (C-n) —/yo-approved→ TO BUILD —/yo-build→ CANDIDATE (C-n) —/yo-ship→ LIVE (C-n)
                                         PROPOSAL (C-n) —/yo-rejected→ the thread continues
/yo-try        → result → /yo → /yo-propose, or closed with no change
/yo-park-it    → a parked item at any time
```

Legal moves depend only on what is pending:

- `/yo-approved` needs a live proposal.
- `/yo-build` needs an approved delta or a named defect.
- `/yo-ship` needs a tested candidate.
- `/yo-propose` needs an open thread.
- `/yo-rejected` needs a live proposal.
- `/yo-exit` is always legal and clears a command left as running; while Yo is off, `/yo` turns it on.
- All other commands are always legal while Yo is on. While it is off, nothing is enforced.
- While Claude is running `/yo-build` or `/yo-ship`, only `/yo-park-it`, `/yo-status` and `/yo-try` are accepted; when it is waiting for the human, the same command again with a sentence is accepted too.

Every message the human sees from Yo carries the banner: the small lowercase `yo` mark on top, alone in a short code block, and the message below it as ordinary text, which wraps to the width of the screen (on a phone the text is not squeezed beside the mark or cut at a fixed column).

````
```
╷ ╷╭─╮
╰─┤╰─╯
╰─╯
```
✓ Approved. SPEC.md updated.
Next: /yo-build when you want it built.
````

The hook draws it for every message it answers or refuses, including write denials, except the `/yo-exit` confirmation, which is plain text because Yo is off from that moment. Claude draws it for every piece of text it writes while Yo is on, including a statement made before a tool call: there are no bare sentences. While Yo is off nobody draws it, neither the hook nor Claude, and the Stop hook does one check only: if Claude's last message carries the mark, it tells Claude once to resend it as plain text without the mark. The rule is in `CLAUDE.md` and `.yo/rules.md`, so it is soft for text between tool calls, which no hook sees. For the last message of a turn the Stop hook checks it: when Yo is on it reads that message from the transcript and, if it does not begin with the mark's code block, tells Claude once to resend it with the banner; when Yo is off it checks only that the mark is absent (above). Only the mark is in a code block, so its strokes line up; the message is not. While a thread is open, every reply Claude writes under `/yo` and `/yo-propose` has `Thread: <name>` as the first line after the mark, and the Stop hook checks that line as it checks the banner. Claude's replies carry no status line: the human reads state with `/yo-status` and the status line. The one exception is a warning: when the audit found files outside the allowlist, the reply says so in words.

## 8. Guardrails and enforcement

| Layer | Mechanism | Strength |
|---|---|---|
| Rules | `CLAUDE.md` pointer, `.yo/rules.md` and command files | Soft |
| Visibility | Custom status line (the line above Claude Code's mode line), in this order: `yo │ <doing now> │ trying: <name> │ <waiting for you> │ live <C-n>`. Doing now is talking, building C-n, shipping C-n or idle, with "waiting for your answer" when a command waits; the `trying:` part shows only while an experiment is open; waiting for you is "C-n proposed: approve or reject", "C-n built: ready to ship", "C-n approved: ready to build" or "nothing waiting". The reply footer starts with `Thread: <name>`, then `trying: <name>` while an experiment is open, then the queues | Soft |
| Prompt hook | Rejects any message not starting with a command; rejects illegal moves; assigns IDs; writes the command verbatim into its record; appends to `log.tsv` | Hard |
| Tool hook | Runs before every tool Claude uses (installed for all tools, not only file edits). Blocks file writes outside the current command's allowlist (below); blocks every tool during a relayed turn; blocks Claude from starting any Yo command itself (the Skill tool with a `yo` name); blocks file writes outside the project (except the system temp folder, this project's folder under `~/.claude/projects/`, and `~/.claude/plans/`; both the target and these folders are compared after links are resolved, so a linked memory folder still counts); blocks any Bash command that names a `protect` entry (below), also while Yo is off | Hard (protect: tripwire) |
| Permissions | Deny rules in `.claude/settings.local.json` mirroring the allowlist | Hard |
| Post-turn audit | After each turn the hook lists files changed outside the command's write allowlist (from `git status`), logs each to `log.tsv` as `violation`, and shows the count in the footer; it does not revert them | Detect |
| Audit | `log.tsv`, never read by Claude unless asked | Record |

Write allowlist per command:

| Command | May write |
|---|---|
| `/yo` | The thread folder under `.yo/threads/`, and the purpose line and status of a seeded note in `.yo/known/` the human corrected or confirmed |
| `/yo-propose` | The thread folder, `.yo/changes/C-n.md` |
| `/yo-approved` | `SPEC.md`, the change's status |
| `/yo-build` | Product on branch `build/C-n`, `.yo/changes/C-n.md` |
| `/yo-try` | The experiment folder under `.yo/try/` |
| `/yo-ship` | Deploy outputs, tags, `.yo/changes/C-n.md` |
| `/yo-park-it` | The parked item's file under `.yo/park/` |
| `/yo-rejected`, `/yo-status` | Nothing (the hook answers) |

Hook responsibilities (mechanical, no model tokens): number and name assignment, file skeletons, recording the human's text verbatim, updating `state.json`, regenerating `INDEX.txt`, appending to `HISTORY.txt`, recording Claude's final reply in the open thread, rewriting `PROPOSED.txt`, and appending each command it answers, with its reply, to the open thread (to the change file once an approval has closed the thread), so `NOW.txt` and the thread show every turn. `/yo-park-it` may be handled by the hook alone with no model call.

Writes made through Bash are not path-gated (the tool hook sees the command but cannot know which files it touches), except for `protect` entries; the post-turn audit finds writes inside the project, and nothing sees writes elsewhere.
Protect. `protect` lists paths and command words the human never wants touched (a live deployment, a backup server, a phone alert). Paths match after `~`, `$HOME` and relative paths are expanded (in a command, against its working directory; in a protect entry, against the project folder, so `scripts/backup_data.sh` protects that file), and only at whole path parts (`/x/trading` does not match `/x/trading-live`); command words match whole words (`systemctl`, `rsync`, `ssh`, `ntfy.sh`). Protect applies while Yo is off too: it is the one rule that `/yo-exit` does not suspend. `/yo-approved` refuses a Build and release section whose commands name a protect entry, and the ship script refuses a `deploy.sh` that does. The list is an approved line `- Protect: …` in the Build and release section, which `/yo-approved` copies into `.yo/config.json`. `yo init` proposes it in the init proposal: its scan reads the documents the analysis reads plus `CLAUDE.md` (scan only, never sent to the model) and looks for `~/`, `$HOME/` and absolute paths outside the project, and for `systemctl`, `rsync`, `ssh` and `crontab`. It never proposes a path under `~/.claude/`, which holds Claude's own memory and plans. Protect is a tripwire, not a sandbox: a script can reach a protected path without naming it, so a project with something precious outside it is tried in a clone with sandboxed or denied shell access as well.

Hook-answered replies: `/yo-park-it`, `/yo-approved`, `/yo-rejected`, `/yo-status` and `/yo-exit`, and every refusal, are decided and carried out by the hook alone: it applies the diff, parks, records or refuses exactly as before, and nothing depends on Claude. Each result starts with `✓ ` (done) or `✗ ` (refused) and is written for a person: plain sentences, short lines. When the hook shows a result itself (no relay), it colours the whole message, green after `✓` and red after `✗`, and a `⚠` line yellow; the yo mark stays uncoloured, and the colour is set again on every line, in case a terminal resets it at a line break. Claude Code renders these colour codes in the terminal (checked live after [[C-054]]). A refusal says what was not done, why in a few words, and the one thing to do next (a legal command, spelled out). A success says what was done and, where useful, the next command. Only when Yo is OFF or the audit has a warning, one `⚠` line is added. There is no pending-counts footer except in `/yo-status`.
Relayed replies. `relay` in `.yo/config.json` chooses how hook results reach the human. It is `false` by default: the hook shows its result itself (the "blocked by hook" message, which may look greyed out) and no model turn is spent. Claude Code cannot tell a message typed on a phone through Remote Control from one typed in the terminal (the transcript and the hook input record both alike), so the human sets `relay` to `true` when working from the phone, where blocked messages do not show. With `relay` on, so that the human sees every result as an ordinary reply, the hook does not block: it passes the turn to Claude with the result and the instruction to reply with exactly that text inside the banner and nothing else (plain text, no banner, for the `/yo-exit` confirmation). During a relay turn the PreToolUse hook denies every tool, and the Stop hook checks that the reply contains the result text, asking once to resend it if not. For a refused message Claude is told it was refused and must not answer, act on, or comment on its content. A relay costs one short model turn. One case always blocks, with the result in the "blocked by hook" message: an error in the hook itself, because Claude cannot be relied on then. Shell commands typed with `!` never reach the hook or Claude, so Yo cannot reply to them.

Write denials (the tool hook refusing a write) follow the same rules instead of the bare `yo: …` line. They name the file, say what the active command may write, and say which command could write it, or that the file is hook-managed. Example: `✗ I held back a write to SPEC.md. While you're in /yo, only .yo/talk-to-me/commit/ may change. SPEC.md changes only when you type /yo-approved.` One shared function builds every refusal and denial message.

Hook failures. The hook catches its own errors. It logs each to `log.tsv` as `hook-error` with the event and the message, and `/yo-status` shows the last one. A hook that runs longer than 20 seconds stops itself and counts as an error, so a hook can never spin on unseen; a naming search that finds no free name in 1,000 tries is an error too. An error in the prompt hook blocks the message with a `✗` that says Yo hit an error and where the log is, instead of letting it through unenforced. The hook cannot report that it did not run at all (not loaded, not trusted, no `python3`), so Claude checks for it: when a message starts with a Yo command and Claude's context holds no `[yo]` line, the hook did not run; Claude says so in one plain sentence, without the banner, and does nothing else.

## 9. Reading and cost

- The human reads any record locally: `.yo/INDEX.txt`, `.yo/changes/C-n.md`, etc.
- Chat replies are short and name the thread, change or experiment, never its file path; detail lives in the file.
- Claude reads `state.json` and `INDEX.txt` at session start and follows `[[ID]]` wikilinks only when the task touches that item. It never bulk-reads `.yo/` history, and never reads `.yo/archive/` or the parking lot unless asked. The wiki is how Claude makes sense of past conversations and artifacts.
- **Related items in context.** So that the wiki is used, not only kept, the hook adds one `related:` line to the `[yo]` context of `/yo`, `/yo-propose` and `/yo-build`: the names of items the current thread or change links to and that link to it (from the backlinks in `INDEX.txt`), and items whose titles (and, for an experiment, the Outcome line of its result) share a meaningful word with the message (changes, threads, experiments and parked items alike; common words such as "the", "fix" or "yo" do not count), neighbours first, newest first, at most eight names with their titles and no file contents. Words match by stem ("relay" and "relayed" are one word). Withdrawn changes are left out: each was replaced by a later proposal that contains it. Rejected changes stay, marked "(rejected)", because a rejection is a decision Claude should see before proposing the same idea again. Claude opens one with `.yo/scripts/yo show <name>` only when it matters. No line when nothing is related.
- Seeded notes rank below `SPEC.md` and approved changes: related items list them after work records, marked "(unreviewed)", and where a note disagrees with `SPEC.md` or an approved change, those win.
- Start a fresh session (`/clear`) after each completed loop; state is in files. Only the human clears; Yo tells them what clearing would save. After `/yo-approved`, `/yo-ship` and a bare `/yo-park-it`, Yo's own message adds one line, `/clear now saves ~31k tokens a message (65k → 34k); everything is in Yo.`, with the numbers read by the hook from the session transcript: the context size of the session's latest turn and of its first. The line is left out when the saving is under 10k tokens or the transcript cannot be read. It never appears in the status line.
- Mechanical work (reports, ship scripts) runs from scripts and schedules, on a cheaper model where a model is needed at all.

## 10. Operations outside the command loop

- Daily reports and the release package are produced by scripts, triggered by a schedule, not by a human message.
- `.yo/RUNBOOK.md` documents every ship step so a human can run it on another machine or when Claude is unavailable. Scripts update `state.json`, so state stays correct.
- **Getting Yo.** Yo lives in one repository, the Yo repo. Any machine gets it with `git clone <url> && cd yo && ./install.sh`, which puts `yo` on the `PATH` (a link to `bin/yo`); the clone must stay on disk, because `yo init` copies from its `template/` folder. `yo self-update` runs `git pull --ff-only` in that clone and tells the human to run `yo init --update` in each project that should take the new version. A project holds its own copy of `.yo/scripts/yo` and its commands, so it works without the clone until the next update. The remote URL is the human's to publish; Yo never pushes by itself.
- **Build and release.** Every project's `SPEC.md` has a short section `## Build and release`: how to build, test, run, version and release that project, and which steps are outward (publish, deploy, tag, anything that leaves the machine), with a dry run or rollback line where one exists. It holds commands and steps only, not behaviour. Building, experimenting and shipping work in any project, not only the Yo repo: the earlier rule that limited them to the Yo repo (`C-026`) is replaced. Yo does not guess it: it learns it at `yo init` (next bullet). When the section is missing, `/yo-build` and `/yo-ship` are refused with a `✗` that points to the proposal waiting from init, or to `yo init --update` if none is waiting. The section records the files it came from; when one has changed, `/yo-build` and `/yo-ship` stop and say to run `yo init --update`. An outward step is never run unless the section lists it and `/yo-ship` names it first. `test.sh` and `deploy.sh` in `.yo/scripts/` are generated from the section, never hand-kept elsewhere: `yo init`, `yo init --update` and every `/yo-approved` rewrite them from the one command in backticks on the line `- Test: `…``, and on a line `- Deploy (outward): `…``. With no such Deploy line there is no `deploy.sh`. `/yo-approved` refuses a section whose Test or Deploy line has no backtick command, or more than one. The ship script runs only these two and never falls back to scripts elsewhere in the project. It refuses to ship when there is no test step, unless the section says `Test: none` in so many words. It runs `test.sh` with `build/C-n` checked out, and refuses when the main branch is not an ancestor of `build/C-n`, so the merged tree is the tested tree. When the project's tools need a runner, the command names it (`uv run pytest`, not `pytest`, when there is a `uv.lock`); the fallback used when the model is unavailable follows the same rule.
- **Learning the project at init.** After installing, `yo init` analyses the project once, without asking, and leaves the result as one live proposal for the human to read and approve with `/yo-approved` (or reject with `/yo-rejected`). The analysis reads the project's documentation and configuration, not its source code: README, `docs/`, architecture notes and decision records, CHANGELOG, CONTRIBUTING, manifests, lockfiles, CI configuration, Makefile, the header comments of scripts, and git tags and commit messages. Yo says so here and in `yo init`'s output: it does not read code. If the project has no `SPEC.md`, the proposal is a comprehensive first `SPEC.md` (purpose, behaviour, structure and the Build and release section); if it has one, the proposal adds or updates only the Build and release section. Each section of the proposal names the documents it came from, and anything the documents do not settle is marked `unknown`. A spec drawn from documents says what they claim, not what the code does; the human reading the proposal is the check, and later gaps go through `/yo` or `/yo-build fix:`. The analysis runs the human's `claude` in print mode with read tools only and writes one draft; without `claude` on the `PATH`, init writes the same proposal from the detected files alone, with the rest `unknown`. `yo init --no-analyse` skips it. `yo init --update` repeats the analysis only when a source file recorded in the section has changed, and proposes the update the same way. The proposal is created and numbered by the script, as for any change.
- **Seeding the wiki at init.** So that the graph starts with what the project already knows, `yo init` (and `yo init --update`) writes `.yo/known/`, a folder of seeded notes, from two sources:
  - Claude's memory for this project (the files under `~/.claude/projects/<this project>/memory/`, except the index `MEMORY.md`): one note per memory file, named `mem-<its name>`, holding its text verbatim with its `[[links]]` rewritten to the matching `mem-` names. Conversation history (the `.jsonl` transcripts) is never read: it is large, noisy and may hold pasted secrets.
  - The documents the analysis reads (README, `docs/`, decision records and the rest, never code): one note per document, named `doc-<its path>`, holding its path, a one-line purpose, and links to the other documents and memories it mentions by file name or memory name. The purpose comes from the same `claude` print-mode run as the analysis (documents only); without `claude` it is the document's first heading.
  Every seeded note records its source path and a hash of it, and the header `status: unreviewed`. `--update` rewrites a note whose source changed and removes a note whose source is gone; a note the human has marked `status: reviewed` keeps its purpose line. Seeded notes are never sent anywhere and never enter `SPEC.md`. The first `/yo` after init gets one line in its `[yo]` context listing the document notes, so the human can correct any purpose there; Claude edits only the purpose line, under `/yo`, and marks the note reviewed when the human confirms it.
- `yo init <dir>` installs the commands, hooks, status line and the `.yo/` layout (scripts included) into a project, with only the footprints in section 4 outside it. `yo init <dir> --update` moves an old `.yo/talk-to-me/` folder to `.yo/threads/` and rewrites that path in Yo's records, renames any scratch copy of the spec still named `<thread>-SPEC.md` to `.txt` and refreshes the managed files and removes a managed command file that was renamed. The hooks do nothing in a folder without `.yo/state.json`. Init asks the human to start a new Claude Code session (`/exit`, then `claude`) only when something Claude Code reads at session start changed: on a fresh install, or when the Yo hook entries or status line in `.claude/settings.local.json`, the `yo` command or agent files under `.claude/`, or the Yo block in `CLAUDE.md` differ from before init ran. Otherwise it says no restart is needed, because the hooks run the updated script, and Claude reads `.yo/rules.md`, on their next use. When the project is a git repository and its tree was clean before the update, `yo init --update` commits the files it changed in one commit, `update: yo init --update`, so no hand commit is needed; when the tree was not clean it commits nothing, says so, and leaves every file as it is, so the human's own work is never swept into it. `yo init <dir> --update` also upgrades a project that still uses the old name `clauder`: it installs `scripts/yo`, repoints the hooks, status line and permission rules, removes `scripts/clauder` and the old command files, and replaces the old block in `CLAUDE.md`. It also retires `/yo-tell-me`: it removes that command file and the `yo-teller` agent (managed files only), merges each old question and its answer (`Q-n` and `A-n`, in `.yo/tell-me/`) into one `.yo/qna/QNA-n.md` with the answer under `## Answer`, deletes the old files, and rewrites every `[[Q-n]]` and `[[A-n]]` link in `.yo/` to `[[QNA-n]]`. It also upgrades a project that numbers its records `T`, `P`, `Q`, `X`, `B`, `V` and `K`: those files stay where they are as history, are not renamed, and new work uses `C-n` and names from then on (`C-n` continues after the highest `V` number so a tag never repeats).
- **Uninstall.** `yo uninstall` in a project removes `.yo/`, the `yo-` command files and marked hook entries under `.claude/`, the marked `CLAUDE.md` block, the Yo entries in `.claude/settings.local.json` and the lines in `.git/info/exclude` and the pre-commit hook, after listing them and asking the human to confirm. It never touches `SPEC.md`, the product, or anything unmarked. Without the tool, `.yo/UNINSTALL.txt` lists the same steps by hand. A project with Yo removed keeps its `SPEC.md` and its history in git.
- **Migration to `.yo/`.** `yo init <dir> --update` upgrades a project that still uses `yo-work/` (or the older `work/`): it renames the folder to `.yo/`, moves `scripts/yo`, `scripts/ship.sh` and `RUNBOOK.md` into it, moves the Yo hook entries, deny rules and status line from `.claude/settings.json` to `.claude/settings.local.json`, rewrites every path in them and in `CLAUDE.md`, removes Yo's old `.gitignore` lines, adds the git exclude lines and the pre-commit hook, untracks the Yo files, and keeps `[[links]]` as they are, since they name items, not folders. A `scripts/test.sh` or `deploy.sh` the project already had is kept in place and is a candidate step for the next Build and release proposal, not deleted.
- **Command files survive git.** Because the `yo-` command files under `.claude/` are kept out of git, a commit that stops tracking them (the one a migration makes) deletes them from any other checkout it reaches: a merge into `main`, a pull in another clone, a checkout of an older commit and back. Claude Code then no longer knows the `/yo*` commands, while the hooks and status line keep running. So `yo init` keeps a copy of every command and agent file in `.yo/commands/` and `.yo/agents/`, and Yo restores any that are missing: the ship script after a merge or a rollback, and the prompt hook whenever it runs. The hook restores silently when the message still works; if a `/yo*` message arrived as plain text because its file was missing, it blocks with "✗ Yo's command files were missing and are restored; send that again." `yo init` and `yo init --update`, when they stop tracking Yo files, say that other checkouts lose the command files when the commit reaches them, and that the next prompt there or `yo init --update` restores them. `yo init --update` reports files it restored, so "nothing changed" never hides a repair.
- `yo init <dir> --update` also drops the date from existing names: each thread, experiment and parked item named `YYYY-MM-DD-<title>` is renamed to `<title>` (a clash gets `-2`; its folder, its own files such as `<thread>-SPEC.txt` and `<experiment>-result.md`, and every `[[link]]` to it in `.yo/` are renamed or rewritten to match). Items named `T-n`, `X-n` and the like are left alone.
- **History.** `.yo/HISTORY.txt` keeps everything said in the session chat while Yo is on, for reference: each entry has the time, the command and its item (`13:42 /yo back-on-after-exit`), the human's message verbatim, every answer the hook gives itself (status, approvals, refusals, write denials), and Claude's final reply of the turn. Tool calls and their output are not in it (Claude Code's own transcript keeps those). The hooks append to it; Claude never writes it, it costs no model tokens, and it is never trimmed. It is plain text, so it is not a node in the wiki graph, and it lives in `.yo/`, so it is never committed. `yo watch` in a second terminal prints its end and follows it as it grows, until stopped. Yo never opens a window or a pane by itself.
- **Claude's replies are recorded by the hook.** At the end of each `/yo` and `/yo-propose` turn the Stop hook appends Claude's final reply to the open thread's file, under `## Claude`, with the mark removed, and turns each change number and existing item name in it into a wikilink. Claude does not write notes into the thread file (a write costs tokens); it writes there only what a command asks for (a prototype under `code/`, the scratch copy of the spec).
- **No tokens for bookkeeping.** Records, copies, history and indexes are written by the hooks and scripts, never by Claude, unless the record needs Claude's judgment (a proposal, a build or ship record, an experiment's result).
- **Reading the proposed spec.** `yo spec` shows the whole `SPEC.md` as it would be if the live proposal were approved: the proposal's diff is applied to a temporary copy, added lines are drawn green and removed lines red, under a header that names the proposal and counts the changed lines. With no proposal live it shows the current `SPEC.md` unmarked, so the spec is always on screen. It runs in a second terminal like `yo watch`, costs no model tokens, and redraws whenever `SPEC.md`, `state.json` or the live change file changes, until stopped; `yo spec --diff` shows only the changed parts, for a long spec. At the end of every turn the hook also writes the same text, plain, to `.yo/PROPOSED.txt` (hook-managed, never written by Claude) for an editor pane. It is a shell command and not a slash command, because it is for the human to read and needs no model turn.
- **Obsidian.** The vault is the `.yo/` folder, never the repository root, so Obsidian does not index the project's own Markdown or create `.obsidian/` in the repository. Because `SPEC.md` lives outside it, the hook writes a read-only mirror `.yo/SPEC.md` (hook-managed, never written by Claude, exempt from the audit) at the end of every turn and right after `/yo-approved`; its first line says it is a mirror and that `SPEC.md` changes only through Yo. The `[[C-n]]` links of its Approvals list then resolve inside the vault. The repository's own `SPEC.md` is not in the vault, so no wikilink has two targets. `yo init --link-spec` makes the mirror a symlink instead, for those whose Obsidian follows symlinks; that is not the default, because it is not verified everywhere.
- `.yo/config.json` is edited by the human. It holds `try_budget`; `passthrough`, a list of extra slash commands that the prompt hook lets through unchanged, in addition to the built-in ones; `main`, the main branch; `protect`, copied from the approved Protect line; and `relay` (default `false`), whether Claude repeats hook results as ordinary replies (section 8).

## 11. Edge cases

- Messages that are not from the human (a background task's notification, a helper agent's report delivered into the session) are passed through to Claude unchanged: the prompt hook neither refuses them nor records them, and they never change which command is running. Their text is data for Claude, not a command.
- A refused message never leaves a command marked as running: when the hook refuses a message while the previous `/yo` or `/yo-propose` turn is still marked running (its turn ended without the Stop hook clearing it), the hook clears it first, since those commands only last one turn.
- Claude asks a question during a command: the human answers by typing that command again with a sentence.
- Pasted logs or files go after the command.
- A mixed request: Claude does only the stated command and names the command the rest needs.
- A thread with no spec change closes when the next build, try or ship starts; an abandoned experiment keeps its `-result` file so it is not repeated.
- A history of decisions is not kept in `SPEC.md`; the reason for a change is in the commit message and the change file. `SPEC.md` keeps only the list of links in section 14.

## 12. Build order

1. Folder layout, `state.json`, and the ID-assigning script.
2. `CLAUDE.md` and the command files.
3. Hook message wording and status line.
4. Hooks (prompt and tool), each tested with a deliberate violation.
5. `INDEX.txt` generation.
6. Ship scripts, `.yo/RUNBOOK.md` and the Build and release analysis.
7. `yo uninstall` and the migration to `.yo/`.
8. Optionally, package as a plugin for reuse across projects.
9. Live checks in a scratch project: `/yo-try`, a rollback said in a sentence after `/yo-ship`, stopping a command with a sentence, and the status line, each exercised once; the outcomes are recorded in the build record.

## 13. Open questions

- `/yo` is the only command for conversation; there is no long name and no alias.
- Whether Obsidian draws edges from quoted header links is unverified; the human checks the graph after the first build.
- Decided: one number per change and names by title for everything else; one file per parked item; scratch copies of the spec are plain text, so the graph shows only records. Verified: hooks in Claude Code 2.1.340 (prompt block, tool deny, stop).

## 14. Approvals

Every approved proposal adds one line to this list, so `SPEC.md` links to the changes behind it and the wiki graph shows those links. The line is part of the proposal's diff: `.yo/scripts/yo diff` adds it, so the human sees it before `/yo-approved`. A line is a wikilink to the change followed by its intent. The reason for the change stays in the change file, not here. Lines `P-001` to `P-006` are from before changes were numbered `C-n`; those files stay as history.

- [[P-001]] Rename `/ship` to `/ship-it`
- [[P-002]] Hook-answered replies start with a done or rejected mark
- [[P-003]] `SPEC.md` lists every approval as a wikilink
- [[P-004]] /clauder-exit and /clauder-enter turn clauder off and on
- [[P-005]] File names, retired status, Bash audit, ship commit, spec catch-up, live checks
- [[P-006]] Rename to Yo with yo- commands; add yo-propose, yo-rejected, yo-status
- [[P-007]] One number per change (C-n); no numbers typed; other records named by date and t
- [[C-009]] Rename work/INDEX.md to INDEX.txt so the index is not a node in the Obsidian gra
- [[C-010]] Retire /yo-tell-me and its agent; ask questions with /yo; old Q and A pairs beco
- [[C-011]] Threads close by themselves when a change is approved or a build, try or ship st
- [[C-013]] yo init --update commits the files it changed, only when the tree was clean
- [[C-015]] Scratch spec copies are plain text (not graph nodes); correct section 13
- [[C-017]] Name threads, experiments and parked items by title, without the date; existing
- [[C-019]] /yo is the only conversation command; remove /yo-talk-to-me and close
- [[C-021]] Plain-language hook messages for blocks and denials; drop the pending footer fro
- [[C-023]] Add a vertical mermaid flow diagram to the spec; status line says talking during
- [[C-024]] Show the lowercase yo banner with a vertical line on every message
- [[C-025]] Document how any repo gets Yo: clone, install.sh, yo self-update
- [[C-026]] Build, try and ship are only for the Yo repo; other projects get the spec side o
- [[C-027]] A hook mirrors the open thread to work/NOW.txt; yo watch shows it live
- [[C-032]] Replaces C-026: Yo learns the project at init; yo-work/; yo uninstall
- [[C-034]] Sentences after build, try and ship replace reply: abort rollback
- [[C-036]] /yo turns Yo back on; retire /yo-enter; Claude knows Yo while off
- [[C-038]] yo spec shows the proposed spec live; banner rules, who answers, thread records,
- [[C-039]] Yo lives in a hidden .yo/ kept out of git; Obsidian vault is .yo/ with a SPEC.md
- [[C-040]] Yo restores its command files when git removes them
- [[C-042]] Welcome, plain words, and every hook result relayed by Claude in the banner
- [[C-047]] Tool hook on every tool, no self-started Yo commands, easier park, related items
- [[C-049]] Related items leave out withdrawn changes and mark rejected ones
- [[C-051]] Safe in a real repo: generated test and deploy, committed CLAUDE.md block, main branch, protect
- [[C-052]] Meaningful thread names, the thread name in every reply and the footer, and a bare park closes the thread
- [[C-054]] Seed the wiki at init from Claude's memory and documents (unreviewed); README opens with what Yo adds; the yo mark on top; relays off by default; coloured hook results if they render
- [[C-055]] Hook results coloured in full: green for done, red for refused, yellow warning line
- [[C-058]] Init asks for a new session only when commands, hooks, status line or the CLAUDE.md block changed
- [[C-060]] A fix with no spec clause leaves the build queue (yo spec-gap, run by Claude); a retried fix is named as a fix
- [[C-061]] Protect fixes: relative entries count, the scan skips ~/.claude, linked memory folders allowed, and the spec says protect holds while Yo is off
- [[C-063]] Experiments are kept, named well, titled with their outcome, continuable, and findable
- [[C-064]] An experiment stays open until the human ends it in words; /yo-try always continues it; Claude names it; Try: <name> in the status line; it runs alongside discussion, builds and ships
- [[C-066]] The status line and footer show the open experiment as 'trying: <name>'
- [[C-067]] No banner while Yo is off; hooks time out; status line order; renamed bare threads get their name as title; the hook records Claude's replies; HISTORY.txt replaces NOW.txt
- [[C-068]] Make the knowledge-graph README official: for new users, Why Yo vs OpenSpec and a corrected Spec Kit, knowledge graph section
- [[C-069]] /clear savings line after approve, ship and bare park; replies name threads without file paths; talk-to-me/ becomes threads/

## 15. Build and release

This repository is Yo itself; its product is `bin/yo`, `template/` and `install.sh`.

- Build: no compile step, because `bin/yo` is a script. `/yo-build` edits the product (`bin/yo`, `template/`, `tests/`), then runs the test line.
- Test: `python3 -I -m unittest discover -s tests`; it must pass before a candidate is ready.
- Release: `.yo/scripts/ship.sh` merges `build/C-n` into `main` and tags `C-n`. Outward steps: none (no publish or deploy). The human publishes the remote URL.
- Update installed projects: `yo init --update` in each project.
