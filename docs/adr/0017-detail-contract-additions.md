# 0017. Detail contract additions

- Status: Proposed
- Date: 2026-12-07

## Context

The v1 snapshot can draw the six chart blocks, and it cannot yet carry the fields a detail screen needs: a timestamp, the windows a block can serve, a title, a descriptive base band, a smoothed line, the hold band, a zone per night, stress and recovery minutes, a weekday summary, a weight anchor, the interval level, stacked labels and a total, a forest window, and lag labels.

The forest interval in the engine is the 5th to 95th percentile of a bootstrap, which is 90 percent. The weight slope interval is the 10th to 90th percentile, which is 80 percent. DESIGN.md said that 80 percent intervals are stated in the caption. That sentence covered the forest as well, and it was wrong for the forest.

The brief engine already emits a smoothed series, a regime, and minute fields on brief blocks. The API fixtures are not produced by that engine. There is no snapshot producer in this repository. `tests/generate_api_fixtures.py` is the only writer of `tests/fixtures/api/`.

## Decision

Add the optional keys to the snapshot schemas and to `GET /v1/blocks/{id}`. The operation takes an optional `days` query and returns one chart block, or 401, 403, or 404. The Android shell does not call it and does not draw the new keys. A missing key stays missing. The client keeps the drawing it already had.

The base band rule is fixed:

For a line block with at least 14 present values in its window: the center is the median of the present values, and the half width is 1.4826 times the median absolute deviation of those values, never below a floor passed in by the caller. `base_low` is the center minus the half width and `base_high` is the center plus the half width. This is the same location and scale as `indices.robust_z`. With fewer than 14 present values the keys are omitted. The band never draws as provisional. It is a descriptive display band, not a test, and it says nothing about cause.

The fatigue hero draws the hold band from `hold_low` and `hold_high`. The fixtures that carry a base band put it on a second, non-hero line block. The fixture floor is 0.05. That is the caller's floor, not a new universal constant.

Two fixture choices are stand-ins, because the fixtures are not brief-engine output:

- `regime` uses the first and last present values. `dir` is `up` when the last value is at least the first, and `down` otherwise. `i` is the last present index. This is not the engine CUSUM. The snapshot shape is `{dir, i}`.
- `stress_min` and `recovery_min` split a 100 minute pool around the balance value, 50 plus or minus 40 times the balance clipped to -1 and 1. A missing balance stays missing in both arrays.

Weekday index 0 is Monday. `ci_level` is 0.90 on a forest block and 0.80 on a weight block. The percentile constants in the engine are named, and the numeric engine output does not change.

`validate_snapshot` checks the new keys. The rule that `n` below 14 requires `early` applies only to a block that carries a new key. `chart_forest_one.json` has `n` 10 and `early` false, and it stays valid. A heatmap label key is a JSON key, so a series id that matches an Oura app field name is not used as a label key. The id stays on the cell.

## Consequences

- The 16 existing fixture files stay byte for byte identical. Four new synthetic files carry the keys.
- The base band rule does not move after this approval.
- Drawing the keys is a later change. This decision does not change Android source or a golden.
- A client shows the weekday summary and the running total only for the window the keys were computed for.
- The contract does not relax a finding because an app already shows a similar number.
