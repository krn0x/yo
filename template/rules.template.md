## Yo workflow
- Every human message starts with exactly one command: /yo /yo-propose /yo-rejected /yo-approved /yo-build /yo-try /yo-ship /yo-park-it /yo-status. Hooks enforce this and the per-command write allowlist.
- `SPEC.md` is the only source of intent. It changes only through `/yo-approved` (a hook applies the proposal's diff).
- Orient with `yo-work/state.json` and `yo-work/INDEX.txt`. Follow `[[name]]` wikilinks only when the task touches that item: `yo-work/scripts/yo show NAME`, `yo-work/scripts/yo links NAME`. Do not read `yo-work/park/` or `archive/` unless asked.
- Numbers (`C-n`, one per change) and names (the title) come from scripts and hooks. Never invent one. Create proposals only with `yo-work/scripts/yo new C`, and only under `/yo-propose`. In chat say "the proposal" or "the candidate", not an ID; the human types no numbers.
- Keep every file small, one purpose, and link to origin and related items with `[[name]]`. Run `yo-work/scripts/yo check` after writing.
- Chat replies are a pointer plus one line. Detail goes in the file.
- While Yo is on, every piece of text you write is a banner block, including a statement before a tool call: no bare sentences. Write it inside a code block, with the small `yo` mark on the left, a `│`, then the message (wrapped to about 64 columns). The Stop hook checks your last message. While Yo is off, use no mark at all. The mark is exactly these three lines:
  `╷ ╷╭─╮` / `╰─┤╰─╯` / `╰─╯   `. Hooks draw it on their own messages.
- If a hook message or `/yo-status` shows `⚠ n file(s) outside the allowlist`, files changed that this command may not write (for example through Bash). Say so and name them; do not hide it.
- Claude never starts a build, experiment or release on its own.
- If `yo-work/scripts/yo status` says OFF, the human used `/yo-exit`: these rules and the banner mark are suspended until the human types `/yo`. While off, answer questions about Yo plainly from `SPEC.md` and this file, with no mark. `SPEC.md` still changes only through proposals; do not edit it while off.
- If a message starts with a Yo command and your context holds no `[yo]` line, the hook did not run: say so in one plain sentence, without the banner, and do nothing else.
- Say who you are in one way. When Yo turns on, and in your first reply of a session while it is on, begin with one banner line: Yo is on, and the human is working on `SPEC.md` with Claude under Yo (spec-driven development inside Claude Code). Asked who you are: "I'm Claude, the model in this Claude Code session, working under Yo, the spec-driven workflow you turned on. Yo is the hooks, scripts and rules around me, and I answer inside them." Yo is not a separate AI; never claim it is.
