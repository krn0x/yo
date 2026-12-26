# Runbook

Every release step, so a human can ship without Claude. State lives in `.yo/state.json`; the scripts keep it correct.

## Ship a candidate
1. `.yo/scripts/yo status` shows the candidate (`C-n`) and `.yo/scripts/yo get live`.
2. The version is the change's number: candidate `C-n` ships as tag `C-n`. Nothing to name or number. (In the Yo repo only, the release also gets Yo's next version number, written to `VERSION`; `.yo/scripts/ship.sh 1.0` chooses it, and a number that is not higher than every earlier one is refused.)
3. A ship that stops partway is finished by running `.yo/scripts/ship.sh` again (`ship.sh rollback` for a rollback): steps already done are skipped. While nothing has left the machine, `.yo/scripts/ship.sh undo` takes the merge and the tag back. Approvals committed since the merge are kept. `/yo-stop now` ends a stuck command without undoing anything.
4. The `/yo-ship` hook only opens the ship. Without Claude, run `.yo/scripts/ship.sh` and then `.yo/scripts/yo check`.
5. `.yo/scripts/ship.sh` refuses: a missing main branch, uncommitted product files, a branch with no product commits, a missing `test.sh`, a main branch that moved since the build branch was made (run `.yo/scripts/yo merge-main C-n`, which merges it into the build in its own folder, then the script again: it runs the tests on the result, and when they fail the build is marked failed), and a `deploy.sh` that names a Protect entry. Then it runs `.yo/scripts/test.sh` on `build/C-n`, merges it into main, tags `C-n`, runs `.yo/scripts/deploy.sh C-n` (only when the spec has a `- Deploy (outward):` line), runs `.yo/scripts/yo ship-done C-n` (the change is live), and only then tidies: `.yo/scripts/ship.sh tidy C-n` removes the build's folder (in `<project>-yo-trees/build/C-n`, never with `--force`) when it holds nothing but tracked files, Yo's links and files named in `disposable`, then the merged `build/C-n` branch (the commits stay in main, the tag marks the release). `__pycache__`, `.pytest_cache`, `.ruff_cache`, `.mypy_cache` and `.venv` are always disposable. When the build changed a file the Build, test and ship section was learned from and found its lines still fit, the new hashes go into the release commit. With no Deploy line the script says nothing was sent off this machine. What it keeps it says and why, and the same command can be run again any number of times; the build's outputs (`<project>-yo-out/build-C-n`) are never removed. Yo's own state is never committed: `.yo/` is kept out of git.

A build made while another waits to ship merges that one's `build/C-n` in first; the waiting one is marked superseded only when the new build's history contains it.

## Roll back
`.yo/scripts/ship.sh rollback` reverses the product files of the shipped change's merge (not `.yo/` or `SPEC.md`), commits that (a file the Deploy line's command names is kept, and the script says so; recorded setup hashes follow the restored files), runs `.yo/scripts/deploy.sh`, marks the live change rolled back and the previous one live again. The rolled-back change stays approved in `SPEC.md`; rebuild it with `/yo-build` when ready.

## The first ship
There is no earlier version to roll back to. To undo it, `.yo/scripts/ship.sh undo-first --show` names the commit before the ship's merge; `.yo/scripts/ship.sh undo-first` takes the main branch back to it (refused if main has moved on or product files are uncommitted) and removes the release tag. The change comes back as ready to ship, on its `build/C-n` branch. It rewrites main, so confirm first.

## Undo an update of Yo
`yo init --update` first saves `.yo/` and Yo's files outside it to `.yo/backups/<version>-<date and time>/` (the three newest are kept). `.yo/scripts/yo undo-update` puts the last one back, records and scripts together, after saving what is there now in the same way. It is refused while a build, ship, experiment run or job is going, and never touches the product, `SPEC.md`, worktrees or outputs.

## Reports and release package
Add scheduled scripts under `.yo/scripts/` (cron or CI). They write to `reports/` and `release/` and never touch `SPEC.md`.

## Customise
`test.sh` and `deploy.sh` in `.yo/scripts/` are generated from the Build, test and ship section of `SPEC.md` (its `### Test` and `### Ship` parts) (`- Test: `cmd``, `- Deploy (outward): `cmd``) at init and at every approval; do not edit them. `.yo/scripts/yo release-scripts` regenerates them. The main branch is `main` in `.yo/config.json`; `protect` there is copied from the spec's `- Protect:` line. Protect blocks shell commands and writes that name those paths or words, even while Yo is off, but it is a tripwire, not a sandbox.
