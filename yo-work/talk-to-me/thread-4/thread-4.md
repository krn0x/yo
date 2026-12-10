---
id: thread-4
type: thread
status: closed
date: 2026-12-10
title: thread-4
outcome: "spec changed [[C-039]]"
---
# thread-4

## Human


## Human
> what's the git status

## Human
> you need to make sure the yo folder is git-ignored. people abuse and shit in claude sessions. we don't want all that to get committed and pushed up to git.

## Claude
Keeping Yo's records out of git. Facts: this repo has **no remote** (nothing pushed yet), but 107 files under `yo-work/` (and the old `work/`) are tracked and sit in 105 commits, so the threads, including everything typed, are already in local history. And today `/yo-approved` and `ship.sh` explicitly `git add` `yo-work/`, so ignoring the folder breaks them (an ignored path makes `git add` fail).
Proposal shape:
- **Ignore it locally, not in a committed file:** `yo init` writes `/yo-work/`, `/.claude/commands/yo*.md`, `/.claude/agents/yo-*.md` into `.git/info/exclude` (per clone, never committed, never pushed), instead of a `.gitignore` line. The repo then shows nothing of Yo except `SPEC.md`.
- **Stop committing records:** `/yo-approved` commits only `SPEC.md`; `ship.sh` commits no state, so the "commit the records first" step I keep doing disappears and "tree clean at the end" means the tracked tree.
- **Hooks out of shared files:** the hook entries, deny rules and status line move from `.claude/settings.json` (shared) to `.claude/settings.local.json` (not committed by convention), so others cloning the repo do not get hooks pointing at a missing script. `CLAUDE.md`'s block is shared; the pointer could go in `CLAUDE.local.md` instead, which I believe Claude Code reads but have not verified.
- **Trade-offs:** no history of the records and nothing shared with a team; `uninstall` gets simpler. Records can be backed up by hand if wanted.
- **Already-committed history:** `yo init --update` can `git rm -r --cached` the folder going forward, but removing it from past commits (and so from any later push) means rewriting history; that is your call and I would not do it unasked.

## Human
> i'm planning to go live with this one day on a public repo, so i want no history also. thoughts?

## Claude
Going public with no history: because there is **no remote yet**, nothing needs scrubbing in place. Two routes:
- **(a) Fresh history (my pick):** when you publish, make an orphan branch holding the current tree (without `yo-work/`, with `SPEC.md`), commit it once ("initial"), and push only that branch. The real history stays in your local clone, never leaves it. Safest: nothing old can leak, because it is never sent.
- **(b) Keep product history:** rewrite every commit with `git filter-repo` to drop `yo-work/`, `work/` and the Yo parts of `.claude/`. Keeps who-changed-what for `bin/yo` and tests, but rewrites all hashes and tags (`C-025`, ...), and needs the tool installed.
Two leaks to check either way, beyond the records: my commit messages carry `Claude-Session:` links (some commits have them) and your git author email is on every commit (the spec also names no private path, but check). Route (a) removes both from view; (b) needs the messages rewritten as well.
What Yo can do: a `yo publish-check` that lists tracked files under `yo-work/`, commit-message session links, author emails, and anything under `.claude/` still tracked, so you see the leaks before the first push. Not building anything now; this is for a later proposal.

## Human
> note that any user would be worried that a non-dot-folder has been added (yo-work), with potentially the thing getting pushed to git.

## Claude
Fair: a visible, non-dot `yo-work/` next to the code looks like something to commit. We chose it visible only so Obsidian's graph could see it ([[C-032]] discussion). You now read the spec with `yo spec` and `NOW.txt`, so that reason is weak. Recommendation:
- **Rename to a dot folder, `.yo/`** (shorter, and `ls` and most file trees hide it). Reopens the Obsidian trade-off: Obsidian will not index it inside a vault; open `.yo/` itself as a vault if you want the graph.
- **Three layers so it cannot be pushed by accident:** (1) `.git/info/exclude` lists `/.yo/` and the `yo*` files under `.claude/`; (2) a local `pre-commit` hook (in `.git/hooks`, installed by `yo init`) refuses a commit that stages anything under `.yo/`, with a plain message, so even `git add -f` is caught; (3) `yo init` runs `git rm -r --cached` on any already-tracked Yo files going forward.
- **Say it at init:** `yo init` prints "Yo's files are in .yo/, kept out of git on this machine only (.git/info/exclude); `SPEC.md` is the only Yo file in your repo."
- Another clone does not inherit the exclude or the hook: `yo init` there sets them up again, and `yo publish-check` (later) warns if anything of Yo's is tracked.
This needs a migration `yo-work/` to `.yo/` (as C-032 did for `work/`), and every `yo-work/` path in the spec, hooks and tests changes.

## Human
> we opened obsidian in the repo root, which i think we should not. what's the benefit of it? instead i think you should keep a copy of the repos's SPEC.md (maybe an ln -s, but i'm not sure if obsidian will pick it up), and that gets all the wikilinks instead of the repo's original.

## Claude
Why the repo root was the vault: only so `SPEC.md`'s `[[C-n]]` Approvals links and the records in `yo-work/` sat in one vault and resolved. The costs: Obsidian also pulls in every other `.md` in the repo (README, docs) as notes, and creates `.obsidian/` in the repo root. Your idea is better: vault = the Yo folder alone, which then needs a copy of `SPEC.md` inside it.
- **Copy, not symlink (my pick):** the hook writes a read-only mirror `.yo/SPEC.md` (hook-managed like `NOW.txt`), refreshed at the end of every turn and right after `/yo-approved`. It is safe because `SPEC.md` only changes through approvals, so nothing is edited in the mirror; the file header says "mirror, edit the repo's SPEC.md only through Yo". The links in its Approvals list then resolve inside the vault.
- **Symlink:** Obsidian on desktop generally follows symlinks, but I have not verified it, and mobile and some sync tools do not. Keep it as an option (`yo init --link-spec`), not the default.
- **Name clash:** the mirror and the repo's `SPEC.md` share a name, but the repo root is never in the vault, so every wikilink still resolves to one file.
- `.yo/` stays excluded from git, so the mirror is never pushed either.

## Claude
Proposal drafted: [[C-039]]. `yo-work/` becomes hidden `.yo/`, kept out of git (`.git/info/exclude`, a pre-commit guard, untrack going forward; no history rewrite), hooks move to `settings.local.json`, only `SPEC.md` is committed by `/yo-approved`, and the Obsidian vault is `.yo/` with a read-only `SPEC.md` mirror (symlink optional). Fresh-history publishing is described, `yo publish-check` is left for later. Full proposed spec: `yo-work/talk-to-me/thread-4/code/thread-4-SPEC.txt`.
