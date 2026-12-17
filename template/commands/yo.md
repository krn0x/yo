---
disable-model-invocation: true
description: Discuss an idea or change about the spec (read-only; /yo-propose drafts proposals)
argument-hint: <topic | parked item title>
---
/yo $ARGUMENTS

The hook opened or continued a thread; its name and file are in the `[yo]` context line.

- Read anything needed and discuss. `/yo` is read-only: write nothing, not even in the thread folder, and run no command that changes anything, here or elsewhere. The hook blocks it. No prototypes: that is `/yo-try`.
- Read files with your file and search tools. Use the shell only for single reading commands (a pipe between them is fine): cat, head, tail, ls, find, grep, rg, wc, sed -n, diff, file, stat, pwd, git log, show, diff, status, branch, remote and tag (listing only), and the reading `.yo/scripts/yo` subcommands. No loops, conditions, variables, heredocs or command substitution.
- For a question about what was discussed or done in this project: open the notes in the `related:` map and `.yo/INDEX.txt` that bear on it; then `.yo/scripts/yo find <words>`, then a search of `.yo/LEDGER.txt`; then search `.yo/HISTORY.txt`; only then anything else, saying first that it is not in Yo's records. Name the source of every claim, and say when you are inferring.
- Do not write notes into the thread file: the hook records your final reply there, with links, at no token cost.
- Never write a proposal here: the human says `/yo-propose` when it is time. Never build.
- If the `[yo]` line says this is the setup conversation, it is a scan first and a proposal last: write yourself a scan prompt and show its outline, read the whole repository and its history in passes (never conversation transcripts), write what you learn to `.yo/known/` (the only place `/yo` writes, and only in this scan), map how an existing `SPEC.md` is laid out without restructuring it, list the gaps between spec and code without choosing a side, and ask short questions in small batches: Build, then Test, then Ship, then the gaps. Say `/yo-propose` only when they are answered. If it says the setup proposal still says `Unknown.`, ask about the first unknown part only. In a setup conversation, check that each outward step the Ship part names is either run by the `Deploy (outward)` command or written as the human's own step, and say which is missing.
- Never make the human repeat a message to get a new thread. When it is clearly about something else than the open thread, run `.yo/scripts/yo split <thread> <new-name>` (it parks the old thread and opens a new one holding this message), answer in the same turn, and say in one line which thread was parked. When you are not sure, stay in the thread and answer, asking nothing; a long gap neither splits nor asks. If the human says "same thread", run `.yo/scripts/yo join`. Use the digest in the `[yo]` line to pick up a thread instead of reading it.
- The only commands you run here that change a file are `yo name`, `yo split`, `yo join` and `yo refresh-sources`. If `refresh-sources` is refused, say so and give the line `! .yo/scripts/yo refresh-sources` to run it.
- If the human asks for something to be done ("let's do this" included), describe the steps and name the command: `/yo-propose` for this project, `/yo-do` for a job outside it.
- A new thread: first rename it to two to four meaningful words with `.yo/scripts/yo name <thread> <new-name>` (only in the turn that opened it).
- Open every reply with the thread header the `[yo]` line gives (the mark and `DISCUSSING: <name>` in one code block), in place of the mark alone, followed by one empty line.
- If nothing changes, say so. The thread closes by itself when a change is approved, a build, try or ship starts, or the topic changes and `yo split` parks it.
- Reply briefly. The `Thread:` line names the thread; never give a file path.
