---
id: Q-004
type: answer
answers: [[Q-004]]
---
# Answer to [[Q-004]]

Only partly. `SPEC.md` has changed twice since it was seeded, both through `/approved`. I checked this against the git history of `SPEC.md` and by searching it for each behaviour.

**In the spec**
- [[P-001]] renamed `/ship` to `/ship-it`.
- [[P-002]] added the `✓` and `✗` reply marks, and it names `/talk-to-me close` and the hook-answered commands.

**Built or decided but not in the spec**
- `/<cmd> reply: …` and `/<cmd> abort` for answering a running command. The spec only says the human "answers under the same command".
- The `retired` status for older versions.
- `/approved` being applied by the hook with no model call. The spec still says Claude applies the diff, apart from the one line in §8 from [[P-002]].
- `/talk-to-me` threads continuing until closed, with approval closing the origin thread.
- `clauder init` and `init --update`, the `work/config.json` file, and the list of built-in commands that pass through the hook.
- The `/approved`-must-be-on-`main` rule is still only an idea.

I haven't been editing `SPEC.md` for most of what we built. The rule is that it changes only through `/approved`, so those behaviours stay out of the spec until a proposal brings them in, and I wasn't proposing them. The product has drifted ahead of its own spec.

Use `/talk-to-me` to fix that. I'd bundle the missing behaviours into one proposal that brings the spec back in line with what's built, and then take the `main` rule and the other open gaps in [[T-003]].

Pending: proposal 0/1 · to build 0 · candidate 0/1 · next: /talk-to-me, /tell-me, /try, /park, /build fix:, /ship-it
