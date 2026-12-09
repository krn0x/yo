---
id: 2026-12-09-commit-the-update-changes-2
type: thread
status: closed
date: 2026-12-09
title: commit the update changes
outcome: no change, moved on
---
# commit the update changes

## Human
> commit the update changes

## Claude
Committed the files left by `yo init . --update` after [[C-011]]: `scripts/yo` and the two `/yo` command files. No spec change.

## Human
> make sure the yo summary line above te "auto mode on" doesn't show "thread 2026-12-09-commit-the-update-changes-2-blah-blah" kind of things a million times under thread, proposal, build, candidate, whatever. tell me if this makes sense.

## Human
> Make sure the yo summary line (status line) doesn't repeat long names like `2026-12-09-commit-the-update-changes-2...` under thread, proposal, build, candidate. Does this make sense?

## Claude
Yes. The status line prints `yo │ <command> <name> │ thread <name> │ proposal <C-n> │ build <n> │ candidate <C-n> │ live <C-n>`. Since threads are named by date and title, the thread name shows twice (in the running command and in `thread`), and it is long.

Proposed line, same fields, short values:
`yo │ idle │ thread open │ proposal C-012 │ to build 1 │ candidate C-011 │ live C-011`
- **Running command:** the command only, and a change number when the command works on a change (`yo-build C-012`); never a thread or experiment name.
- **Thread:** `open` or `-`, not its name (the name is in the reply and in `/yo-status`).
- **Changes:** `C-n` as now; they are short.

`/yo-status` keeps the full names. The spec only says the status line shows "the mode and pending queues", so this is a small defect-style fix, not a spec change: `/yo-build fix: status line prints long thread names` would do it, and `/yo-propose` is only needed if you want the exact line written into the spec.
