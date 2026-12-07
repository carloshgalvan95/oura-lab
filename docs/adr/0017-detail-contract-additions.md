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

Fixture `regime` calls `cusum_shift` on the present values of the line. `dir` and `i` are that result, and `i` is the day index of the onset. When `cusum_shift` returns nothing, the key is omitted.

Fixture stress minutes are two seeded series, `stress_high_min` and `recovery_high_min`, both non-negative. A night the fixture already marks missing is missing in both series. `stress_ok` is true when `stress_high_min` is present. Balance is recovery minus stress, in minutes, with no extra scale. Those rows pass through `stress_balance`. The block keeps one entry per day in the window, and a day that function leaves out stays missing.

Weekday index 0 is Monday. `ci_level` is 0.90 on a forest block and 0.80 on a weight block. The percentile constants in the engine are named, and the numeric engine output does not change.

`validate_snapshot` checks the new keys. The rule that `n` below 14 requires `early` applies only to a block that carries a new key. `chart_forest_one.json` has `n` 10 and `early` false, and it stays valid.

## Consequences

- The 16 existing fixture files stay byte for byte identical. Four new synthetic files carry the keys.
- The base band rule does not move after this approval.
- The detail draws the trend keys when a snapshot carries them. It does not call the blocks endpoint.
- A client shows the weekday summary and the running total only for the window the keys were computed for.
- The contract does not relax a finding because an app already shows a similar number.
