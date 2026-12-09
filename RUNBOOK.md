# Runbook

Every release step, so a human can ship without Claude. State lives in `work/state.json`; the scripts keep it correct.

## Ship a candidate
1. `scripts/yo status` shows the candidate (`C-n`) and `scripts/yo get live`.
2. The version is the change's number: candidate `C-n` ships as tag `C-n`. Nothing to name or number.
3. The `/yo-ship` hook only opens the release. Without Claude, run `scripts/ship.sh` and then `scripts/yo check`.
4. `scripts/ship.sh` refuses uncommitted product files and a branch with no product commits, runs `scripts/test.sh` if present, merges `build/C-n` into main, tags `C-n`, runs `scripts/deploy.sh C-n` if present, then `scripts/yo ship-done C-n` and commits the state (`work: C-n live`).

## Roll back
`scripts/ship.sh rollback` reverses the product files of the live change's merge (not `work/` or `SPEC.md`), commits that, runs `scripts/deploy.sh`, marks the live change rolled back and the previous one live again, and commits the state. The rolled-back change stays approved in `SPEC.md`; rebuild it with `/yo-build` when ready.

## Reports and release package
Add scheduled scripts under `scripts/` (cron or CI). They write to `reports/` and `release/` and never touch `SPEC.md`.

## Customise
Edit `scripts/test.sh`, `scripts/deploy.sh` (create them) and `YO_MAIN` (default branch `main`).
