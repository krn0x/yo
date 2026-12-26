---
disable-model-invocation: true
description: Reject the live proposal, or throw away unshipped changes one at a time, newest first, from a menu
argument-hint: [reason]
---
/yo-rejected $ARGUMENTS

The hook works out the choices. Ask the question the `[yo]` line gives with the AskUserQuestion tool, exactly as given and with no answer filled in; after a choice the hook may give the next question: ask that one the same way. The hook reads each choice and does all of it itself: never run a git command or edit a file for this.

**With a proposal waiting,** the menu offers to reject it, or to keep it and throw away unshipped work. **With none waiting,** it offers the unshipped changes one at a time, newest first. Nothing is thrown away before the last choice. When the human names an older change, say why the menu starts at the newest: a newer build holds the work of the older ones. Taking out an older change and keeping a newer one is a new proposal (`/yo-propose`).

Then do what the hook says: report the result in plain words (what went, what is left, what is ready to ship) or, only when it says git cannot revert, name the clashing text and draft the proposal it describes, in this turn. After going back, a closed question, or when the tool is not available, say nothing was changed and name what still waits. An answer typed instead of picked changes nothing: read it and answer it.

If your context has no `[yo]` line, the hook did not run: say so in one plain sentence and do nothing else.
