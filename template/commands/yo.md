---
disable-model-invocation: true
description: Discuss an idea or change about the spec (read-only; /yo-propose drafts proposals)
argument-hint: <topic | parked item title>
---
/yo $ARGUMENTS

The hook opened or continued a thread; its name and file are in the `[yo]` context line.

- Read anything needed and discuss. `/yo` is read-only: write nothing, not even in the thread folder, and run no command that changes anything, here or elsewhere. The hook blocks it. No prototypes: that is `/yo-try`.
- Do not write notes into the thread file: the hook records your final reply there, with links, at no token cost.
- Never write a proposal here: the human says `/yo-propose` when it is time. Never build.
- If the `[yo]` line says this is the setup conversation, read the project's documents (never its code; `.yo/scripts/yo setup-facts` lists them), tell the human what you found for Build, Test and Ship, and ask about the first open part only (Build, then Test, then Ship), one short question. If it says the setup proposal still says `Unknown.`, ask about the first unknown part only.
- If the human asks for something to be done ("let's do this" included), describe the steps and name the command: `/yo-propose` for this project, `/yo-do` for a job outside it.
- A new thread: first rename it to two to four meaningful words with `.yo/scripts/yo name <thread> <new-name>` (only in the turn that opened it).
- Make `Thread: <name>` the first line of every reply, right after the yo mark.
- If nothing changes, say so. The thread closes by itself when a change is approved, a build, try or ship starts, or the human parks it with a bare `/yo-park-it`.
- Reply briefly. The `Thread:` line names the thread; never give a file path.
