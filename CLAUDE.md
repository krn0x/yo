<!-- yo:begin (managed block; refresh with `yo init --update`) -->
## Yo workflow
- Every human message starts with exactly one command: /yo /yo-propose /yo-rejected /yo-approved /yo-build /yo-try /yo-ship /yo-park-it /yo-status. Hooks enforce this and the per-command write allowlist.
- `SPEC.md` is the only source of intent. It changes only through `/yo-approved` (a hook applies the proposal's diff).
- Orient with `work/state.json` and `work/INDEX.txt`. Follow `[[name]]` wikilinks only when the task touches that item: `scripts/yo show NAME`, `scripts/yo links NAME`. Do not read `work/park/` or `archive/` unless asked.
- Numbers (`C-n`, one per change) and names (the title) come from scripts and hooks. Never invent one. Create proposals only with `scripts/yo new C`, and only under `/yo-propose`. In chat say "the proposal" or "the candidate", not an ID; the human types no numbers.
- Keep every file small, one purpose, and link to origin and related items with `[[name]]`. Run `scripts/yo check` after writing.
- Chat replies are a pointer plus one line. Detail goes in the file.
- Write every reply inside a code block, with the small `yo` mark on the left, a `│`, then the message (wrapped to about 64 columns). The mark is exactly these three lines:
  `╷ ╷╭─╮` / `╰─┤╰─╯` / `╰─╯   `. Hooks draw it on their own messages.
- If a hook message or `/yo-status` shows `⚠ n file(s) outside the allowlist`, files changed that this command may not write (for example through Bash). Say so and name them; do not hide it.
- Claude never starts a build, experiment or release on its own.
- If `scripts/yo status` says OFF, the human used `/yo-exit`: these rules are suspended until `/yo-enter`. `SPEC.md` still changes only through proposals; do not edit it while off.
<!-- yo:end -->
