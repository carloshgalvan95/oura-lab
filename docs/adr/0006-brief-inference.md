# 0006. Brief inference without a model

- Status: Accepted
- Date: 2026-12-01

## Context

[ADR 0005](0005-brief-engine-and-analytics-file.md) put the deterministic brief in `src/oura_lab/brief/` and left forecasts, habit tests, and candidate ranking for a later change. The validator already allows those chart classes. `stats.py` returns a Benjamini-Hochberg rejection mask and a normal interval for Hedges' g. The private design needs q-values, a permutation test, and a bootstrap interval. The brief must still pass the validator, and it must not call a model or the network.

## Decision

Inference stays in this package. `oura-lab brief` now fills forecasts, habit contrasts, the lag matrix, an optional configured cycle, an optional weight trend, and ranked candidates. The strong-finding input of the quiet-day rule is the real habit and lag result.

q-values are computed in the engine: sort the p-values and set `q_i` to the running minimum of `p_(k) * m / k`. Habit tests use a two-sided permutation test of the mean difference (1500 draws, seed 11) and a bootstrap interval for g (500 draws, seed 11, 5th and 95th percentiles). The pooled standard deviation is floored at half the metric floor. Lag cells call `stats.spearman` with 1000 permutations and seed 7. The normal interval from `stats.hedges_g` is not used as that interval.

The forecast log is an optional CSV outside the warehouse. It is written only when `forecast_log_path` is set. One row is kept per target day and metric. The weight log is read and is not written. A missing state file means nothing has been shown. The command does not record newly shown fingerprints.

Forest, lag-map, and dose charts stay `early: true` even when `n` is at least 14. A candidate's own `early` flag still follows `n < 14`. A cumulative sleep gap below 0.05 hours does not become a candidate. A habit or lag score of zero is not ranked.

## Consequences

- A quiet day can turn off because a habit or lag result cleared the q or p rule.
- Tests use placeholder names such as Habit A and invented tag codes. Sensitive codes appear only as "Private habit".
- The forecast log and the weight log are local side effects. They are not part of the DuckDB file.
- Charts are still a separate step. This ADR does not draw them.
- I will not add a model call, a network call, or a second brief builder for these results.

## Alternatives considered

- Treat `stats.hedges_g` and `stats.benjamini_hochberg` as drop-in replacements. I rejected this. The mask is not a q-value, and the normal interval is not the bootstrap interval the design asks for.
- Write the forecast log into the warehouse. I rejected this. The brief command stays read-only on DuckDB.
- Publish angles from the top candidate. I rejected this. The validator allows at most two angles, and this engine leaves that list empty for a later step that sees only aggregates.
