# Gradual cutover

The live path is the private legacy pipeline. This package does not touch it. Nothing changes without my explicit OK, and the daily brief is never interrupted. I care more about an app than about this cutover, so the steps stay small. Commands are the ones in the [runbook](runbook.md).

1. Shadow sync. Point `OURA_DATA_DIR` at a copy of the warehouse with its own `tokens.json`. Never copy the live `tokens.json`: refresh tokens are single use, and a shadow run from the live token would invalidate it. No `--backfill`. Run `uv run oura-lab sync`. Rollback: stop and discard the copy, and do not copy its `tokens.json` back onto the live file.

2. Shadow brief. From that copy, run `uv run oura-lab brief --out <shadow-brief.json>`, then `uv run oura-lab validate` on that file and on the legacy brief. Compare structure only: which chart classes and `n` appear. `brief` reads the cooldown state and does not write it, so point `state_path` and `forecast_log_path` away from the live files. Running against the real warehouse needs a preregistration plus my OK. Rollback: delete the shadow brief.

3. Switch. After my explicit OK, the routine's data steps call `uv run oura-lab sync` and `uv run oura-lab brief --out <brief.json>` instead of the legacy scripts. This step waits until cooldown recording exists. Moving the live brief from Spanish to English is a separate OK, before any prompt rewrite. Rollback: point the routine back at the previous scripts and prompt, which stay untouched until the last step.

4. Archive. Move the legacy scripts to a private backup, not into this repo and not deleted. Rollback: move them back onto the live path.
