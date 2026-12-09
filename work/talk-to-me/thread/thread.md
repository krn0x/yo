---
id: thread
type: thread
status: closed
date: 2026-12-09
title: thread
outcome: "spec changed [[C-026]]"
---
# thread

## Human


## Human
> are we ready to use yo on a real repo

## Human
are we ready to use yo on a real repo

## Claude
Mostly yes, for a trial. Evidence: 25 changes shipped on itself, 44 tests pass, install path documented ([[C-025]]).
Gaps: it has only been proven on its own repo (no outside project yet); `/yo-try` failed on first use and was fixed ([[C-025]]); hooks and the allowlist have not met a messy tree with real `src/` and CI.
Suggest: pilot on a small, low-stakes repo; park any friction as it appears.

## Human
> tell me, should we even get into the business of building and shipping in other repo's?

## Human
should we even get into the business of building and shipping in other repos?

## Claude
Recommendation: yes for build, cautiously; ship should stay thin.
- Spec-only Yo (talk, propose, approve) is the core value and is repo-agnostic. Build and ship are what make the spec true, so without them Yo is a notes system ([[SPEC]] purpose).
- Build is generic: a branch `build/C-n` from an approved diff. Low risk, fits any repo.
- Ship is the risky part: "release" means different things per repo (tag, deploy, package). Let each repo define it in its own `RUNBOOK.md`; Yo only runs it and records the result.
- Test: pilot build on one outside repo before promising ship.

## Human
> how do we even know how other repo's build

## Human
how do we even know how other repos build

## Claude
We don't, unless the repo says so. Options:
- Claude infers it (package.json, Makefile, CI files). Works often, guesses sometimes.
- The repo declares it once in `RUNBOOK.md` (build, test, release commands); `/yo-build` reads it and stops if missing. Recommended: explicit, human-checkable ([[SPEC]] principle 8).
- `yo init` could draft a RUNBOOK from what it detects and ask the human to confirm it once.
Check first: what [[RUNBOOK]] already says about build in this repo, and whether init seeds it.

## Human
> I say we do't ship build and ship for other repos, we keep those only for the self repo.

## Human
don't ship build and ship for other repos; keep those only for the self repo.

## Claude
Sound and simpler: other repos get the spec side only (talk, propose, approve, park, status); build and ship stay Yo's own.
Consequences to settle in a proposal ([[SPEC]]):
- Others still need someone to make the product match the spec. Their own Claude session or human does it by hand, outside Yo; Yo then can't record "built/live" for them.
- Hooks/allowlist in other repos would need `/yo-build`, `/yo-ship`, `/yo-try` disabled or blocked there, and `yo init` should not install them.
- Principle 3 and the layout (`src/`, `tests/`) assume the product is built by Yo; this narrows that to the self repo.
- Reversible: build can be added later once a pilot proves the spec-only flow.

## Human (notes for the proposal)
> . Also drop the "Answer in" blah blah at the beginning of your response.

## Human
> tell me which folders in work will actually show up in new repos

## Human
which folders in work will actually show up in new repos

## Claude
`yo init` creates `work/changes`, `talk-to-me`, `try`, `park` (NEW_DIRS in bin/yo, each with a `.gitkeep`), plus `work/state.json`, `log.tsv`, `INDEX.txt` and `archive/`. Folders like `talk-to-me/<name>/` and `changes/` fill as used. Only the Yo repo's own history (C-001 to C-025, threads) stays here. With [[C-026]], `try/` and build/ship folders would still be created but stay empty in other repos.
