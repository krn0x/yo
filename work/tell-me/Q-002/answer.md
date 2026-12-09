---
id: Q-002
type: answer
answers: [[Q-002]]
---
# Answer to [[Q-002]]

`V-001` doesn't exist yet. Nothing has been shipped: there are no version records, no git tags and nothing live. It's the name of the first release, which `/ship-it V-001` would create.

It would ship the current candidate, [[B-002]]. That is the `/ship-it` rename ([[P-001]]) plus the `/approved` diff-fence fix ([[B-001]]).

The spec requires the version to be named, so a stale build can't go out. `V-001` is the next free number, and `/ship-it V-001` is the only form that will be accepted.

Pending: proposal 0/1 · to build 0 · candidate 1/1 · next: /talk-to-me, /tell-me, /try, /park, /build fix:, /ship-it
