---
id: that-result
type: result
date: 2026-12-09
---
# that: result

Aborted by the human before the manual check. Nothing learned about [[that]]'s question: whether `continue: false` with a `stopReason` drops the "operation blocked by hook:" prefix is untested.

- The variant was a few lines in `bin/yo` behind `YO_STOP=1` (worktree removed, never merged). It printed valid JSON.
- The prefix is added by Claude Code, so the only way to know is to run it in a real session.
- Related: [[start-a-new-session-clear]].
