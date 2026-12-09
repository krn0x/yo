# Runbook

Every release step, so a human can ship without Claude. State lives in `work/state.json`; the scripts keep it correct.

## Ship a candidate
1. `scripts/clauder status` shows the candidate (`B-n`) and `scripts/clauder get live`.
2. Next version is `V-<live+1>`; the counter is in `work/state.json`.
3. The `/ship-it V-n` hook creates the version record. Without Claude, create it by editing nothing: run `scripts/ship.sh V-n` and then `scripts/clauder check`.
4. `scripts/ship.sh V-n` runs `scripts/test.sh` if present, merges `build/B-n` into main, tags `V-n`, runs `scripts/deploy.sh V-n` if present, then `scripts/clauder ship-done V-n` and commits the state (`work: V-n live`).

## Roll back
`scripts/ship.sh rollback V-n` reverses the product files of the live version's merge (not `work/` or `SPEC.md`), commits that, runs `scripts/deploy.sh`, marks the live version rolled back, and commits the state. The rolled-back changes stay approved in `SPEC.md`; rebuild them with `/build` when ready.

## Reports and release package
Add scheduled scripts under `scripts/` (cron or CI). They write to `reports/` and `release/` and never touch `SPEC.md`.

## Customise
Edit `scripts/test.sh`, `scripts/deploy.sh` (create them) and `CLAUDER_MAIN` (default branch `main`).
