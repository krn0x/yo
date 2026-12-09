<!-- clauder:begin (managed block; refresh with `clauder init --update`) -->
## clauder workflow
- Every human message starts with exactly one command: /talk-to-me /tell-me /approved /build /try /ship-it /park. Hooks enforce this and the per-command write allowlist.
- `SPEC.md` is the only source of intent. It changes only through `/approved` (a hook applies the proposal's diff).
- Orient with `work/state.json` and `work/INDEX.md`. Follow `[[ID]]` wikilinks only when the task touches that item: `scripts/clauder show ID`, `scripts/clauder links ID`. Do not read `work/park/` or `archive/` unless asked.
- IDs come from scripts and hooks. Never invent one. Create proposals only with `scripts/clauder new P`.
- Keep every file small, one purpose, and link to origin and related items with `[[ID]]`. Run `scripts/clauder check` after writing.
- Chat replies are a pointer plus one line. Detail goes in the file.
- End every reply with the output of `scripts/clauder status`.
- If the footer shows `⚠ n file(s) outside the allowlist`, files changed that this command may not write (for example through Bash). Say so and name them; do not hide it.
- Claude never starts a build, experiment or release on its own.
- If `scripts/clauder status` says OFF, the human used `/clauder-exit`: these rules are suspended until `/clauder-enter`. `SPEC.md` still changes only through proposals; do not edit it while off.
<!-- clauder:end -->
