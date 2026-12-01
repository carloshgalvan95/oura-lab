# 0008. Gradual cutover and legacy scripts

- Status: Proposed
- Date: 2026-12-01

## Context

The live brief still comes from legacy scripts. This package can sync and build a brief, and it does not run on the live warehouse. [The cutover runbook](../cutover.md) is the short sequence. The choices below are proposed, not approved.

## Decision

- At the last step I archive the two legacy scripts that build insights and the dashboard data. I do not port them unless I later note that a function is still missing.
- The package brief stays English. Moving the live brief from Spanish to English is its own OK, before the routine prompt is rewritten.
- Cooldown stays read-only. The state file has one key, `shown`, and each record is `day`, `n_ev`, and `run`. A later idempotent subcommand should record accepted fingerprints. I recommend that. I do not build it here. Letting the routine write the file is the other option, and a wrong shape would turn cooldown off.

## Consequences

- This repository does not gain the private scripts.
- The switch waits until accepted fingerprints are recorded. `oura-lab brief` still does not write that file.
