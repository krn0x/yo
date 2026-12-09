---
id: Q-005
type: answer
answers: [[Q-005]]
---
# Answer to [[Q-005]]

Add `projects/clauder`, the project root. If you add only `work/`, the vault can't see `SPEC.md`, and it's the file you asked to have linked. I haven't tried this in Obsidian, so check the graph after you add it.

- **Why the root:** `SPEC.md` links to `[[P-001]]` and the other proposals in its Approvals list ([[P-003]]), and `RUNBOOK.md` links the other way. Those links only resolve when both ends are in the vault, and they do under the root.
- **Why it still works:** every item's file is named by its ID, so `[[T-001]]` and `[[B-004]]` resolve wherever they sit. `[[SPEC]]` in the INDEX backlinks needs the root too.
- **The cost:** the root vault also shows `template/`, `archive/`, `README.md` and the `.claude/commands/*.md` files, which clutter the graph. In Obsidian go to Settings → Files and links → Excluded files and add `template/`, `archive/`, `tests/`, `scripts/` and `.claude/`. Hidden folders like `.git` are already ignored.
- **Housekeeping:** Obsidian creates `.obsidian/` in the vault root. Add it to `.gitignore`, or it will show up as untracked in `git status`. Run `! printf '.obsidian/\n' >> .gitignore` yourself, since I can't edit the file from a question.

Pending: proposal 0/1 · to build 0 · candidate 1/1 · next: /talk-to-me, /tell-me, /try, /park, /build fix:, /ship-it
