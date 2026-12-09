---
id: Q-006
type: answer
answers: [[Q-006]]
---
# Answer to [[Q-006]]

Yes, both should be fixed. Both come from the file layout, so this isn't a mistake in how you set Obsidian up.

**Two SPECs**
- There are actually five files named `SPEC.md`. Besides the real one in the root, `template/SPEC.md` is the starter copied into new projects. The other three are scratch copies in `work/talk-to-me/T-001/code/`, `T-002/code/` and `T-003/code/`, made while drafting proposals.
- The isolated node is most likely the template or a scratch copy. Because they share a name, `[[SPEC]]` is ambiguous.
- `template/RUNBOOK.md` and `template/CLAUDE.md` have the same problem with `RUNBOOK` and `CLAUDE`.

**Many "answer" nodes**
- Each `/tell-me` saves its answer as `answer.md` in its own folder, so [[Q-001]] to [[Q-005]] all produce a node called "answer". The planned `result.md` files for experiments would repeat this.

**The fixes**
- **Quick fix for Obsidian only:** in Settings → Files and links → Excluded files, add `template/` and `work/talk-to-me/*/code/`. This removes the duplicate SPEC, RUNBOOK and CLAUDE nodes. It can't fix the answer nodes.
- **Real fix for the answers:** name each file after its item (`Q-006-answer.md`, `X-004-result.md`), so every node is unique and links stay unambiguous. Today's spec layout names them `answer.md` and `result.md`, so changing that is a spec change. **Use `/talk-to-me`** to propose it, together with the other file-naming items.

One thing I haven't checked: the headers write origins as `from: [[T-001]]` without quotes. Obsidian may not read unquoted links in properties as edges. If you see P-nodes missing their edge to the thread, tell me, and I'll add that to the same proposal.

Pending: proposal 0/1 · to build 0 · candidate 1/1 · next: /talk-to-me, /tell-me, /try, /park, /build fix:, /ship-it
