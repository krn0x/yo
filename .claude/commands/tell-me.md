---
description: Answer one question. No spec change, no build
argument-hint: <question>
---
/tell-me $ARGUMENTS

- Answer exactly one question. Use the `clauder-teller` agent for wide reading if needed.
- You may run code with no side effects. Save evidence only under `work/tell-me/<Q>/evidence/`.
- Your final message is stored verbatim as the answer by a hook: make it the answer, with `[[ID]]` links to what it relied on.
- If the answer implies a spec change, say "use /talk-to-me" and stop. Never propose a diff here.
- If the human follows up with a discussion, say "this is /talk-to-me now".
