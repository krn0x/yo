---
id: Q-001
type: answer
answers: [[Q-001]]
---
# Answer to [[Q-001]]

Everything works, and one step is waiting for you: run `/approved` to apply [[P-001]]. I checked with the 6 tests, which all pass (log: [[Q-001]]), and `scripts/clauder check`, which found no broken links.

**Where things stand**
- **Self-hosting:** clauder is installed in its own folder. It's a local git repo with no remote, and the hooks work in real Claude Code.
- **[[T-001]]** (open): `/ship` clashed with Claude Code's built-in, so we're renaming it `/ship-it`.
- **[[P-001]]** (live proposal): that rename. It has not been applied to `SPEC.md` yet.
- **`/approved` bug:** `/approved` failed because it cut off diffs containing a code fence. The fix is built as [[B-001]], which is the current candidate and not yet shipped.
- **Live copy:** you installed the fix into `scripts/clauder` with `init --update`, so `/approved` should work now. I haven't run it yet.

**Loose ends**
- **Branch:** you're on `build/B-001`, not `main`, and `scripts/clauder` and the `work/` files have uncommitted changes. Nothing is lost, but the fix isn't on `main` yet.
- **After `/approved`:** run `/build` to carry out the rename, which gives the new `/ship-it` command file. It must also make `init --update` delete the old `.claude/commands/ship.md`, or Claude Code will keep warning about the conflict.
- **Shipping:** nothing has been shipped, so there's no V-001 and `ship.sh` hasn't run for real. Shipping B-001 first would use the old `/ship` name, so I'd wait and ship the rename build instead.
- **Known gap:** Bash writes still aren't path-gated.

Pending: proposal 1/1 · to build 0 · candidate 1/1 · next: /park
