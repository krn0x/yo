---
id: Q-003
type: answer
answers: [[Q-003]]
---
# Answer to [[Q-003]]

I'd do these in order:

1. **`/ship-it V-001`** releases [[B-002]]: the `/ship-it` rename ([[P-001]]) plus the diff-fence fix ([[B-001]]). It runs the tests, merges `build/B-002` into `main`, tags `V-001`, and marks it live. This is the first real run of `scripts/ship.sh`. After it finishes, check `git log` and `git tag` to see the merge. It also brings `main` up to date, since the spec commit currently sits on a build branch.
2. **`/talk-to-me`** on the two gaps from [[T-002]]. They are hook replies that don't say clearly whether they succeeded, and `/approved` running off `main`. The first thread can turn them into proposals.
3. **`/talk-to-me`** on the older known gaps: Bash writes aren't path-gated, and the `retired` version status isn't in the spec.

I'd start with step 1. Shipping first means the proposals in steps 2 and 3 build on a released, tagged base.
