# clauder

A command-driven workflow for Claude Code plus a wikilinked work log of everything you do with Claude. No wrapper: you keep using `claude`. Spec: [SPEC.md](SPEC.md).

## Use it in any project
```
./install.sh                 # once: puts `clauder` on PATH
cd your-project && clauder init     # installs commands, hooks, scripts, work/ wiki
claude                       # start a session; every message must begin with a command
```
`clauder init --update` refreshes managed files. Nothing runs in projects without `work/state.json`.

## Commands
`/talk-to-me` discuss, may propose · `/tell-me` one answer · `/approved P-n` apply proposal to SPEC.md (hook, no model) · `/build` · `/try` · `/ship-it V-n` · `/park kind: text` (hook, no model). `/talk-to-me close` closes a thread.
Replies the hook gives without a model call (`/park`, `/approved`, `/talk-to-me close`, every rejection) start with `✓` (done) or `✗` (rejected). Claude Code labels all of them "blocked by hook"; the mark tells you which it was.

`/clauder-exit` turns clauder off so you can use regular Claude Code in the same folder; `/clauder-enter` turns it back on and warns if `SPEC.md` changed meanwhile. Both are answered by the hook, and the off state survives new sessions.

While `/build`, `/try` or `/ship-it` runs, only `/park` is accepted; answer its questions with `/<cmd> reply: ...` or `/<cmd> abort`.

## The wiki
`SPEC.md` ends with an Approvals list: one `[[P-n]]` line per approved proposal, added to each proposal's diff by `scripts/clauder diff`, so the spec has edges to its decisions in the graph.
`work/INDEX.md` lists every item with status and backlinks. Items are `[[T-007]]`-style wikilinks (works in Obsidian). `scripts/clauder show|links|check`.

## What is enforced
Hooks: reject non-commands and illegal moves, assign IDs, record text verbatim, capture answers (saved as `Q-n/A-n.md`), block writes outside the command's allowlist. Bash writes are not path-gated, so a post-turn audit compares each turn's changed files with the allowlist, logs `violation` lines in `work/log.tsv` and shows `⚠ n file(s)` in the footer. It detects and does not revert.

## File names
No two Markdown files share a name, so each wikilink is one node: `A-n.md`, `X-n-result.md`, `T-n-SPEC.md`; header links are quoted. `clauder init --update` runs `clauder migrate`, which renames old files and quotes old headers.

## Releasing
`scripts/ship.sh V-n` merges, tags, deploys and commits its own state. `scripts/ship.sh rollback V-n` reverses the product files of the live merge, not `work/` or `SPEC.md`.

## Test
`python3 -I -m unittest discover -s tests`
