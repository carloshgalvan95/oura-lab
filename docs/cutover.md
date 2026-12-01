# Gradual cutover

The daily routine is the private pipeline on the machine I use for it. It syncs the Oura API into a DuckDB warehouse, computes analytics, asks a model to pick the day's angle from findings that are already computed, validates, and publishes a chart-only brief as a private Canvas page. Those steps still run from legacy scripts. That is production.

This repository is the public package. `oura-lab sync`, `oura-lab brief`, `oura-lab validate`, `oura-lab lint-canvas`, and `oura-lab canvas` can do the data steps and the chart stamp. Nothing here runs them on the live warehouse. I do not turn the daily routine off, and I do not rewrite it, without my explicit OK. The daily brief is never interrupted. A failed shadow run is discarded. The live path keeps producing the brief.

Each stage below starts only when I say so. Commands are the ones in this repo today. I run them with `uv run` from a checkout, as in the [runbook](runbook.md). I do not put host names, machine paths, token values, or measured numbers in this file.

## Stage 0. Today

Goal. Leave production on the legacy scripts. The package does not touch the live warehouse, the live token file, or the live brief.

Entry condition. This is the current state. No package command is scheduled against the live data directory.

Commands. None. I do not run `oura-lab sync` or `oura-lab brief` against the live data directory.

Exit check. The daily brief still appears on the existing schedule. The live data directory is unchanged by this repository.

Who approves. No change to approve. I approve the move to stage 1 before any shadow run.

Rollback. Stay here. There is nothing to undo.

## Stage 1. Shadow sync

Goal. Run an incremental sync into a copy of the warehouse, then compare shape with the live warehouse. The live directory is not the target.

Entry condition. Stage 0 is still how the daily brief is produced. I have a separate data directory that holds a copy of `oura.duckdb` and is not the live data directory. `OURA_DATA_DIR` for this run is that separate directory. I set it in the environment for the command. I do not pass a path flag. Sync has no directory flag.

The shadow directory needs its own `tokens.json`. I do not copy the live token file into it. Refresh tokens are single use. Sync writes the new pair into `tokens.json` inside `OURA_DATA_DIR` before it uses the new access token. A shadow run that starts from the live refresh token would invalidate the live token. I approve the shadow token file before the first sync. `OURA_INCLUDE_PERSONAL_INFO` stays off unless I have a separate reason to turn it on. I do not use `oura-lab sync --backfill` in this stage. That flag pulls from 2018-01-01 and is a different run.

Commands.

```bash
uv run oura-lab sync
```

Exit check. The process exits 0. Exit 1 means the shadow lock is held, 2 means configuration, and 3 means the token file or the schema. The live data directory is byte for byte the directory I did not point `OURA_DATA_DIR` at.

I then compare, read-only, outside this repository. For each collection table, and not for `sync_log`, I compare the row count and the latest day. Date collections use the day column. Datetime collections use the timestamp column that table stores. `sync_log` gains a row for this run, so its count will not match, and that is expected. I keep the counts and dates in a private note. I do not copy them here. The stage passes when I accept the differences as the incremental window (today plus the overlap days), not as a second history.

Who approves. I do, before the first shadow sync, including the choice of shadow token file.

Rollback. Stop. Leave the live data directory as it was. Discard the shadow directory when I no longer need the comparison. I do not copy the shadow `tokens.json` back onto the live token file. If I pointed `OURA_DATA_DIR` at the live directory by mistake, I stop and I do not start another sync until I know which token file is current. The live scripts stay the production path.

## Stage 2. Shadow brief

Goal. Build a brief from the shadow warehouse and compare its structure with the legacy brief. I do not compare prose, series values, or anything that would be a measurement.

Entry condition. Stage 1 passed for a shadow warehouse I still trust. `OURA_DATA_DIR` is still the shadow directory. `OURA_LAB_ANALYTICS_FILE` points at a private analytics file for this run. That file omits `forecast_log_path` and `state_path`, or points them at copies that are not the live files. `oura-lab brief` reads `state_path` and does not write it. It writes the forecast log only when `forecast_log_path` is set. I do not want a shadow run to append to the live forecast log.

Pointing `oura-lab brief` at the real warehouse is not this stage. That needs my explicit OK and a preregistration, written as an issue or an ADR before the run. The preregistration names the reference, the candidates, the numeric acceptance rule, and the data. I approve it before the run. The threshold does not move afterward. The reserved set is evaluated once.

Commands. The output paths are placeholders I choose outside this repository.

```bash
uv run oura-lab brief --out <shadow-brief.json>
uv run oura-lab validate <shadow-brief.json>
uv run oura-lab validate <legacy-brief.json>
```

`oura-lab brief` already validates the file it writes. I run `oura-lab validate` on both files so the legacy brief is checked with the same rules.

Exit check. Both validate commands exit 0. Exit 1 is a rule failure. Exit 2 means the file or the rules file cannot be read. For `brief`, exit 3 means the warehouse cannot produce a brief.

I then compare structure only. From each `registry` I list `id`, `cls`, and `n`. I note whether `early` is true. I do not compare `verdict.line`, chat text, angle text, or any array under `c`. The same chart id may be missing on one side when that series is absent. That is a structural difference, and I record the id and the class, not the values. The stage passes when I accept that list.

Who approves. I do, before the shadow brief. A run against the live warehouse is a separate approval, after the preregistration above.

Rollback. Delete the shadow brief. The live brief, the live warehouse, and the routine are unchanged. `brief` opens DuckDB read-only. It does not write the database. If a forecast log path was set, I discard that shadow log and I do not replace the live log with it.

## Stage 3. Switch

Goal. The daily routine's data steps call this package instead of the legacy scripts. The model step and the Canvas publishing stay as they are. I do not add `oura-lab canvas` to the routine in this stage.

Entry condition. Stages 1 and 2 passed, and I have given an explicit OK for the switch. The routine's current prompt and scripts are copied aside, still runnable, and I do not edit that copy. Shown fingerprints are recorded after a brief I accept. `oura-lab brief` does not do that write. [ADR 0008](adr/0008-gradual-cutover-and-legacy-scripts.md) states the open choice. I do not start this stage until that recording is in place.

The live brief is Spanish today. The package brief and the validator rules are English. Moving the live brief to English is its own step inside this stage. I give a separate explicit OK before anyone rewrites the routine prompt. The data-step switch does not rewrite the prompt.

Commands. The same commands as stages 1 and 2, with `OURA_DATA_DIR` set to the live data directory only after the OK above:

```bash
uv run oura-lab sync
uv run oura-lab brief --out <brief.json>
uv run oura-lab validate <brief.json>
```

Exit check. Sync exits 0. The brief command exits 0, and validate exits 0. The model step and the Canvas publish still run, and the day's brief is published. A sync or brief failure does not stop me from publishing through the legacy path the same day. See rollback.

Who approves. I do, in writing, before the routine's data steps change. The English prompt is a second OK.

Rollback. Restore the routine's previous prompt and the previous scripts. They stay untouched until stage 4, so this restore is a pointer change back, not a reconstruction. The day's brief still goes out. I do not delete the package, and I do not delete the legacy scripts.

## Stage 4. Archive

Goal. Legacy scripts leave the live path. They move to a private backup. They are not copied into this repository, and they are not deleted.

Entry condition. Stage 3 has produced the daily brief from the package for long enough that I accept it. The backup location exists and is not this repo. The two scripts that build insights and the dashboard data are archived with the rest, not ported, unless I have written down a function that the package still lacks. That exception is a later change, not a silent port.

Commands. None in this repository. The move is on the private machine, outside git.

Exit check. The live path no longer calls the legacy scripts. A copy of each script is in the private backup. This repo's history does not gain those files. The daily brief still publishes.

Who approves. I do, before anything leaves the live path.

Rollback. Move the scripts back from the private backup onto the live path and point the routine at them again, as in the stage 3 rollback. I still do not delete the backup until I decide to.
