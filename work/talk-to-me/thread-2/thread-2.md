---
id: thread-2
type: thread
status: closed
date: 2026-12-09
title: thread-2
outcome: "spec changed [[C-032]]"
---
# thread-2

## Human


## Human
> what next

## Claude
Candidate waiting (built [[C-027]]: NOW.txt mirror, `yo watch`). Open ideas: publish NOW.txt as a live artifact (needs a proposal); say in SPEC that OFF also drops the mark.

## Human
> what does the build candidate do

## Human
> wtf does 26 do?

## Human
> i slept over it and i think instead of denying build and ship what I need is a way for yo to perfectly analyse how to build and ship that repo and actually do that well on that repo.

## Claude
Idea for [[C-026]]'s replacement: instead of refusing, give each project a **recipe** (`work/recipe.md`): how to build, test, run, version and release that repo.
- Made by an analysis pass (read manifests, CI config, README, Makefile, git history and tags) that writes the recipe plus the evidence for each line and what it could not determine.
- The human reviews it once (like a proposal). Build and ship follow only the approved recipe, and stop and ask when the repo no longer matches it.
- Ship is the risky part (publish, deploy, tag). The recipe lists each outward step so it needs explicit approval, and a dry-run or rollback line where one exists.
- Open: is the recipe part of SPEC.md (intent) or a separate hook-managed file (how)? I lean separate: SPEC says what, the recipe says how.

## Human
> how does RUNBOOK differ

## Claude
[[RUNBOOK]] vs the recipe: RUNBOOK.md is one generic, hand-written page of ship steps (ship.sh, rollback; optional `scripts/test.sh` and `deploy.sh` are the only per-project parts). The recipe would be per-project, derived from the repo, cover build as well as ship, and be what Yo reads before acting. Likely shape: the recipe replaces those optional scripts' guesswork, and RUNBOOK stays as the human-readable mirror.

## Human
> this is good. I also need yo to be 100% inside a dot folder (maybe .yo-work instead of work) except for any artefacts that yo edits which the human needs to see. The most important one is SPEC.md.

## Claude
Dot folder: move `work/`, `scripts/yo`, `scripts/ship.sh`, `RUNBOOK.md` and the recipe into `.yo/` (name is yours: `.yo` or `.yo-work`). Visible in the repo: `SPEC.md` and anything the human reads (maybe `NOW.txt`, release notes).
- Cannot move: `.claude/` (Claude Code reads commands, hooks, settings only there) and `CLAUDE.md` (can shrink to a short block that `@`-imports `.yo/rules.md`).
- `scripts/test.sh` and `deploy.sh` belong to the project, not Yo, so the recipe should point at them or at what the repo already has.
- Obsidian: a dot folder is hidden from the vault, so the `[[wikilink]]` graph of threads and changes would vanish. Choose: keep it hidden, or make the vault root `.yo/`.
- Cost: every path in SPEC, hooks, scripts, tests and `yo init --update` changes, with a migration for existing `work/` folders.
- In the Yo repo itself `bin/yo` and `template/` are the product, so they stay visible.

## Human
> good catch. Can obsidian out of the box read a dot folder if it's the overall root? Do we want it to be the root? I thought you said we want the project folder to be the root which is the case in this self repo.

## Claude
Obsidian and dot folders ([[thread-2]]): from memory, not tested here. Obsidian does not index dot-folders inside a vault, so with the project as root a `.yo/` would not appear in the file list, graph or link resolution. A dot folder opened *as* the vault root works. SPEC.md only assumes the project root is the vault (line 50), and a hidden `.yo/` breaks that. Options: (a) vault root = `.yo/` with SPEC.md visible there via a symlink or copy (wikilinks to `[[SPEC]]` then resolve), (b) keep `work/` visible and move only the machinery (scripts, hooks, recipe) to `.yo/`, (c) accept no graph. I lean (b).

## Human
> No need for a dot folder then, maybe just call it yo-work instead of work, just to ensure there isn't a clash of folder names, and make sure everything stays there except SPEC.md which is the file we're helping the human build.

## Claude
Decision direction: rename `work/` to `yo-work/` and put all of Yo's own files in it (scripts, recipe, runbook, logs, state, threads, changes). Only `SPEC.md` stays outside.
- Cannot go inside: `.claude/` (commands, hooks, settings; Claude Code only reads them there) and `CLAUDE.md` (reduce it to a short pointer into `yo-work/`). Both are tool-required, so say so in the spec.
- `RUNBOOK.md` and `scripts/` move in; this repo's own product (`bin/yo`, `template/`, `tests/`) is not Yo's footprint, so it stays.
- Needs a migration in `yo init --update` (rename `work/` and rewrite paths) and a rewrite of every `work/` path in SPEC, hooks, scripts and tests.

## Human
> im afraid of what you just said. What do you mean by everything? What I mean is -- everything that yo adds to the repo. The idea being we should be able to uninstall yo and the repo then loses just this one folder.

## Claude
Correction: by "everything" I meant only what Yo adds, as you do. Test: **uninstall = delete `yo-work/`** plus undo a few marked edits. Yo adds: `yo-work/` (all of it, including scripts, runbook, recipe, state), `SPEC.md` (yours, kept), and three footprints Claude Code forces outside: command files and hook entries under `.claude/`, one marked block in `CLAUDE.md`, one line in `.gitignore`. Code that `/yo-build` writes (`src/`, `tests/`) is the project's product and stays.
- To make uninstall honest: every outside footprint is marked (`yo-` prefixed command files, a `# yo:begin/end` block), and `yo uninstall` removes exactly those, then `yo-work/`. Without the tool, the list is in `yo-work/UNINSTALL.txt`.
- Open: ship/test scripts Yo generates for the project, are they Yo's (inside `yo-work/`) or the project's (kept)? I lean inside `yo-work/`, so uninstall leaves no dangling calls.

## Human
> tell me what we're changing and to end now

## Claude
Summary of what we settled, for the proposal:
1. **Recipe, not refusal** (replaces [[C-026]]): Yo analyses a repo, writes a per-project recipe in `yo-work/`, the human approves it once, and build and ship follow it. [[RUNBOOK]] folds into `yo-work/`.
2. **One folder**: `work/` becomes `yo-work/` and holds everything Yo adds. Only `SPEC.md` stays outside, plus the footprints Claude Code forces (`.claude/` yo- files, one marked `CLAUDE.md` block, one `.gitignore` line).
3. **Clean uninstall**: `yo uninstall` removes `yo-work/` and those marked footprints. `yo init --update` migrates existing `work/`.
Open: the recipe's exact contents; whether generated test/deploy scripts live inside `yo-work/` (I lean yes).

## Claude
Proposal drafted: [[C-028]] (recipe for build and ship, everything in `yo-work/`, `yo uninstall`, migration). Approving the recipe = running `/yo-build` again on the draft; I chose that to avoid a new command. Say if you'd rather have an explicit approval step.

## Human
> why can't we have the recipe in SPEC itself? Otherwise the human has to watch a folder inside yo-work.

## Claude
Recipe in SPEC ([[C-028]] would change): it can live there, as a short section "Build and release" of `SPEC.md`. That is better than my separate file: the human reads and approves it where they already look, through the normal `/yo-propose` and `/yo-approved`, and no special "run build again" approval is needed.
- Analysis becomes a `/yo` ask ("work out how to build and ship this repo"); `/yo-propose` writes the section as a diff with each line citing its source file and each unknown marked.
- Cost: SPEC then holds some mechanism (commands, outward steps), not only behaviour; keep the section to those lines. When the repo drifts (a manifest or CI file changed) build and ship stop and say to propose a recipe update.
- `/yo-build` and `/yo-ship` refuse while that section is missing, and say how to get one.
- The rest of C-028 stands (`yo-work/`, uninstall, migration).

## Human (notes for the proposal)
> and make sure I can read on my phone the proposed full spec. I'm up early and on remote control.

## Claude
Redrafted as [[C-029]] (withdraws [[C-028]]): the recipe is now a "Build and release" section of `SPEC.md` (section 15, with this repo's own lines), approved by the normal `/yo-approved`. Full proposed spec for reading: `work/talk-to-me/thread-2/code/thread-2-SPEC.txt`.

## Human
> build:none? Why? So how come yo-build is working in this repo?

## Claude
"Build: none" in [[C-029]] section 15 was badly worded. It meant no compile or packaging step: `bin/yo` is a script, so nothing turns source into an artifact. `/yo-build` still works because its job is to change the product to match the spec (edit `bin/yo`, `template/`, `tests/` on `build/C-n`) and run the tests; the recipe line only names the extra commands that come after editing. Better wording: "Build: no compile step. `/yo-build` edits the product, then runs the test line." Fix needs a redraft (`/yo-propose`).

## Claude
Redrafted as [[C-030]] (withdraws [[C-029]]): same as before, with the build line reworded to "no compile step; `/yo-build` edits the product, then runs the test line".

## Human
> i see you're still saying "Build, try and ship are only for the Yo repo" in the changes section

## Claude
That line is only the Approvals list entry for [[C-026]] (a log of what was once approved, truncated by the script), not a live rule. [[C-030]] removes the rule itself (the "Scope" bullet). The refusal still exists in `bin/yo` (lines ~133, ~690) and goes away when C-030 is built. Option: mark the C-026 line as replaced, e.g. "(replaced by [[C-030]])", so the list does not read as current.

## Human
> no need if ultimately I'll see the later approvals.

## Human
> when does the audit happen

## Human
> i meant the audit of build and ship

## Claude
Audit of build and ship: the spec has no separate one. The only audit is the post-turn write audit, which also runs after `/yo-build` and `/yo-ship` turns. What exists for those two is a record: the Build section of `C-n.md` (what was built, tests, result), `build-done <C> pass|fail`, the ship script's own checks (refuses uncommitted product files, runs the tests, commits `work: C-n live`) and the Ship record. Gap worth a proposal if wanted: nothing checks that the product diff of `build/C-n` matches the spec delta.

## Human
> okay let me explain. We are trying to ship a feature where yo understands how to build and ship the target repo. When does it learn that? On init ?

## Claude
When does Yo learn how to build and ship? In [[C-030]] not at init: `yo init` is a plain script with no model, so it cannot analyse well. It learns when the human asks in `/yo` ("work out how to build and ship this repo"), which becomes the Build and release section through `/yo-propose` and `/yo-approved`. Until then `/yo-build` and `/yo-ship` refuse and say so.
- Gap: the first-run path is a refusal, which feels like friction. Options: (a) `yo init` ends with "next: /yo work out how to build and ship this repo", and `/yo-status` shows "no Build and release section" as the next step; (b) `yo init` also lists the files it spots (manifests, CI, Makefile) as a hint, still no analysis; (c) a first `/yo-build` with no section opens that `/yo` thread by itself. I lean (a) plus (b).

## Human
> it's clear to me as the user that it should happen at init

## Claude
Agreed: learn at init. Shape for the redraft of [[C-030]]:
- `yo init` finishes the install, then runs a read-only analysis of the repo (headless `claude -p`, read tools only, write only a draft). It creates a thread and a live proposal that adds the Build and release section to `SPEC.md` (each line cites its source file; unknowns marked). The human reads it and says `/yo-approved` or `/yo-rejected`. Without `claude` on the PATH, init writes the same proposal from detected files only, with the rest marked `unknown`.
- `yo init --update` repeats the analysis only when a recorded source file has changed, and proposes the update the same way.
- Open: (1) init spends model tokens, so ask once before running, and offer `--no-analyse`; (2) a project with no `SPEC.md` yet: init proposes a starter SPEC holding just that section; (3) `/yo-build` and `/yo-ship` still refuse while the section is missing, but now the fix is already waiting as the live proposal.

## Human
> spending tokens is fine. repu with no SPEC.MD needs to get a comprehensive one on init. YO needs to be able to read all the documentation that exists to make this happen. I think it is okay not to read code for this purpose. We can say in the documentation that this is what YO does

## Claude
Settled for the redraft of [[C-030]]:
- Init spends tokens without asking (no confirm step). Still worth a `--no-analyse` flag for offline or CI use.
- **Reads documentation, not source code:** README, `docs/`, ADRs, CHANGELOG, CONTRIBUTING, manifests, lockfiles, CI config, Makefile, scripts' headers, and git tags and messages. The spec says in plain words that this is what Yo does and that it does not read code.
- **No `SPEC.md`:** init proposes a comprehensive first SPEC (purpose, behaviour, structure, Build and release) written from those documents, each section naming its sources, unknowns marked `unknown`. **Has a `SPEC.md`:** init proposes only the Build and release section.
- Consequence to state in the spec: a SPEC drawn from docs describes what the docs claim, not what the code does. Gaps between them surface later through `/yo-build fix:` or `/yo`. The human reading the proposal is the check.
- A large first SPEC is one proposal, approved whole, as the spec already allows.

## Claude
Redrafted as [[C-031]] (withdraws [[C-030]]): init learns the project from docs (not code) and proposes a full first SPEC or just the Build and release section; refusals point at that proposal.

## Human
> can the user make changes to the proposal at any time

## Human
> fair enough. Now tell me -- what are the changes from live to the latest proposal ?

## Claude
Live to the latest proposal. Live is C-025. Approved but not shipped: [[C-026]] (build, try, ship only for the Yo repo) and [[C-027]] (NOW.txt mirror, `yo watch`). The proposal [[C-031]] sits on top of the current spec:
- C-031 removes C-026's Scope rule, so C-026 is shipped and then undone.
- Learning at init: docs-only analysis, a full first SPEC or a Build and release section as a live proposal; `--no-analyse`; `--update` redoes it when a source file changed.
- New `## Build and release` section (section 15, with this repo's own lines); build and ship follow it and are refused without it.
- `work/` becomes `yo-work/`, holding scripts, runbook, rules, UNINSTALL.txt; only SPEC.md and the `.claude/`, `CLAUDE.md`, `.gitignore` footprints stay outside.
- `yo uninstall`, and migration of old `work/` through `yo init --update`.

## Human
> since we're withdrawing C-026 shouldn't we say that

## Claude
Yes: say it. [[C-026]] cannot be "withdrawn" (that status is for unapproved proposals; it is approved and built, and [[C-027]] is branched on it). Its correct end is `superseded` by [[C-031]]. Proposed wording for the redraft: put it in the intent line ("Replaces C-026: ...") so the Approvals line reads `[[C-031]] Replaces [[C-026]]: ...`, plus one sentence in the spec's Build and release bullet saying the Yo-repo-only rule is gone. Shipping C-027 still ships C-026's refusal code until C-031 is built.

## Claude
Redrafted as [[C-032]] (withdraws [[C-031]]): the intent now starts "Replaces C-026", and the spec says the Yo-repo-only rule is gone.

## Human
> where is it -- the replaced line
