# 0008. Gradual cutover and legacy scripts

- Status: Proposed
- Date: 2026-12-01

## Context

The daily brief is produced by legacy scripts on the machine I use for that routine. This repository has the packaged steps: `oura-lab sync`, `oura-lab brief`, `oura-lab validate`, `oura-lab lint-canvas`, and `oura-lab canvas`. None of them run on the live warehouse. The routine also asks a model to pick an angle from findings that are already computed, then publishes a chart-only Canvas page. Those two steps are not in the package.

The brief and the validator text are English. The live brief is Spanish. `oura-lab brief` ranks candidates with a cooldown it only reads. [The cutover runbook](../cutover.md) is the sequence I will follow. Nothing in that sequence starts without my explicit OK, and the daily brief is not interrupted.

I have not approved the three choices below. This ADR records them as proposed.

## Decision

Proposed, awaiting my approval.

The two legacy scripts that build insights and the dashboard data are archived at stage 4. I do not port them. If, while I extract them, I find a function the package still needs, I write that down and decide again. I do not copy those scripts into this repository.

The package brief and the validator rules stay English. I do not add a Spanish brief path. Moving the live daily brief from Spanish to English is a step of its own at stage 3. I give an explicit OK before the routine prompt is rewritten. Switching the data steps to the package does not rewrite that prompt.

Cooldown state stays a read. `load_shown` in `src/oura_lab/brief/candidates.py` reads a private JSON file and does not write it. A missing path means nothing has been shown. The file has one key, `shown`. Each fingerprint maps to `day` (an ISO date), `n_ev` (a non-negative integer, the evidence count when it was shown), and `run` (a non-empty string). The run key the brief passes is the last valid day, a vertical bar, and the slot. Novelty is 1 when the fingerprint is new or the stored `run` is this run. It is 0 when the stored day is fewer than five days before today and `n` grew by fewer than three. Otherwise it is 0.7. The constants are five days and three counts. `oura-lab brief` never updates this file, so a fingerprint that was published is not on cooldown the next day until something else records it.

Before stage 3, a follow-up must record the fingerprints I accept, in that shape. I will not implement that here. The options are:

- A new `oura-lab` subcommand that reads a validated brief and writes the shown records. It is idempotent: the same run key stored twice does not change the record, and a repeat of that run still scores novelty 1. The package then owns the shape, the tests, and the errors. The cost is a later feature change, and the command must run only after I accept the brief, not inside `oura-lab brief` itself.
- The routine writes the file. No package change. The cost is that a private prompt can drift from `day`, `n_ev`, and `run`. A missing or empty file means every candidate is new.

I recommend the subcommand. The file shape is easy to get wrong, and a wrong file silently turns cooldown off. Until that command exists, stage 3 can start only if the routine writes this exact shape and I have checked it.

## Consequences

- Stage 4 does not grow this repository with private scripts.
- The live prompt stays Spanish until I approve the English step. The data-step switch can happen first.
- Candidates repeat until shown fingerprints are recorded. I treat that as a blocker for stage 3, not as a reason to write the state file from `oura-lab brief`.
- I will not add the subcommand, a model call, or a change to the daily routine in the change that accepts this ADR.

## Alternatives considered

- Port the insight and dashboard scripts into the package before stage 4. I set this aside. The package already builds the brief those scripts fed, and a port would copy private logic into a public repo before I know it is needed.
- Translate the validator and the brief into Spanish. I set this aside. The public contract is English, and one language keeps the rules testable.
- Write the state file at the end of `oura-lab brief`. I set this aside. A brief I reject would still consume the cooldown, and the command would no longer be free of that side effect.
