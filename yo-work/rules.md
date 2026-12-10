## Yo workflow
- Every human message starts with exactly one command: /yo /yo-propose /yo-rejected /yo-approved /yo-build /yo-try /yo-ship /yo-park-it /yo-status. Hooks enforce this and the per-command write allowlist.
- `SPEC.md` is the only source of intent. It changes only through `/yo-approved` (a hook applies the proposal's diff).
- Orient with `yo-work/state.json` and `yo-work/INDEX.txt`. Follow `[[name]]` wikilinks only when the task touches that item: `yo-work/scripts/yo show NAME`, `yo-work/scripts/yo links NAME`. Do not read `yo-work/park/` or `archive/` unless asked.
- Numbers (`C-n`, one per change) and names (the title) come from scripts and hooks. Never invent one. Create proposals only with `yo-work/scripts/yo new C`, and only under `/yo-propose`. In chat say "the proposal" or "the candidate", not an ID; the human types no numbers.
- Keep every file small, one purpose, and link to origin and related items with `[[name]]`. Run `yo-work/scripts/yo check` after writing.
- Chat replies are a pointer plus one line. Detail goes in the file.
- Write every reply inside a code block, with the small `yo` mark on the left, a `│`, then the message (wrapped to about 64 columns). The mark is exactly these three lines:
  `╷ ╷╭─╮` / `╰─┤╰─╯` / `╰─╯   `. Hooks draw it on their own messages.
- If a hook message or `/yo-status` shows `⚠ n file(s) outside the allowlist`, files changed that this command may not write (for example through Bash). Say so and name them; do not hide it.
- Claude never starts a build, experiment or release on its own.
- If `yo-work/scripts/yo status` says OFF, the human used `/yo-exit`: these rules and the banner mark are suspended until the human types `/yo`. While off, answer questions about Yo plainly from `SPEC.md` and this file, with no mark. `SPEC.md` still changes only through proposals; do not edit it while off.
