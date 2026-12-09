---
description: Answer one question. No spec change, no build
argument-hint: <question>
---
/yo-tell-me $ARGUMENTS

- Answer exactly one question. Use the `yo-teller` agent for wide reading if needed.
- If the agent runs in the background, do not answer yet: wait for its result. Your answer is the message you write after the result arrives; the hook keeps the last one.
- You may run code with no side effects. Save evidence only under `work/tell-me/<name>/evidence/`.
- Your final message is stored verbatim by a hook as the answer (`<name>-answer.md`, next to the question): make it the answer, with `[[name]]` links to what it relied on.
- If the answer implies a spec change, say "use /yo-talk-to-me" and stop. Never propose a diff here.
- If the human follows up with a discussion, say "this is /yo-talk-to-me now".
