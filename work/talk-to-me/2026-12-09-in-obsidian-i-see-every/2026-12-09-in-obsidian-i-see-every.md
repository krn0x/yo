---
id: 2026-12-09-in-obsidian-i-see-every
type: thread
status: closed
date: 2026-12-09
title: In obsidian i see every damned thing connect to index.md and that's the wrong md
outcome: "spec changed [[C-009]]"
---
# In obsidian i see every damned thing connect to index.md and that's the wrong md

## Human
> In obsidian i see every damned thing connect to index.md and that's the wrong md i want to see there. rename index.md to index.txt or somethingso that SPEC.md shows up big.

## Claude
Cause: `work/INDEX.md` has a `[[link]]` for every item, twice (the item and its "Linked from" column), so in Obsidian's graph it is linked to everything and becomes the biggest node. [[SPEC]] only links to the changes in its Approvals list.

Options:
1. **Rename to `work/INDEX.txt` (recommended, what you asked).** Obsidian ignores `.txt`, so it leaves the graph; the file stays readable in the terminal or an editor, with the links as plain text. Cost: you cannot click through it in Obsidian, and `INDEX.md` is named in the spec, `CLAUDE.md`, the hooks and tests, so it needs a proposal.
2. **Keep `INDEX.md` but print names without brackets.** Still opens in Obsidian, no edges. Same spec change, slightly less code churn.
3. **Obsidian only, no change here:** Graph view filter `-file:INDEX` hides it today.

To make [[SPEC]] bigger on top of that, each change file could link back to it, so every change points at SPEC. Optional, separate.

Option 3 works right now; options 1 or 2 need `/yo-propose`.

## Proposal
[[C-009]]: the generated index becomes `work/INDEX.txt` (option 1 above), so it leaves Obsidian's graph. `INDEX.md` is renamed in the spec; the build also renames it in `bin/yo`, the templates, README and tests, and removes the old file.
