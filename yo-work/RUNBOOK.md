# Runbook

Every release step, so a human can ship without Claude. State lives in `yo-work/state.json`; the scripts keep it correct.

## Ship a candidate
1. `yo-work/scripts/yo status` shows the candidate (`C-n`) and `yo-work/scripts/yo get live`.
2. The version is the change's number: candidate `C-n` ships as tag `C-n`. Nothing to name or number.
3. The `/yo-ship` hook only opens the release. Without Claude, run `yo-work/scripts/ship.sh` and then `yo-work/scripts/yo check`.
4. `yo-work/scripts/ship.sh` refuses uncommitted product files and a branch with no product commits, runs `yo-work/scripts/test.sh` if present, merges `build/C-n` into main, tags `C-n`, runs `yo-work/scripts/deploy.sh C-n` if present, then `yo-work/scripts/yo ship-done C-n` and commits the state (`work: C-n live`).

## Roll back
`yo-work/scripts/ship.sh rollback` reverses the product files of the live change's merge (not `yo-work/` or `SPEC.md`), commits that, runs `yo-work/scripts/deploy.sh`, marks the live change rolled back and the previous one live again, and commits the state. The rolled-back change stays approved in `SPEC.md`; rebuild it with `/yo-build` when ready.

## Reports and release package
Add scheduled scripts under `yo-work/scripts/` (cron or CI). They write to `reports/` and `release/` and never touch `SPEC.md`.

## Customise
`test.sh` and `deploy.sh` in `yo-work/scripts/` come from the Build and release section of `SPEC.md` (a project's own `scripts/test.sh` and `deploy.sh` are used when there are none there). Set `YO_MAIN` for a default branch other than `main`.
