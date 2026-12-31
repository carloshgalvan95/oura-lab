# API contract

Version 1 of the client API is `api/openapi.yaml`. The JSON Schemas are in `api/schemas/`. A client is read-only. It draws charts from a snapshot and does not compute them.

The caller is the subject of the bearer token. No path and no body names a user.

## Versioning

The path starts with `/v1`. Each payload carries `schema_version` with the value `1`. Inside v1, changes are additive. A client ignores keys it does not know. The optional `domains.sleep`, `domains.night_vitals`, `domains.activity` and `domains.heart` objects follow that rule; their keys are listed in `api/schemas/domain-sleep.schema.json`, `api/schemas/domain-night-vitals.schema.json`, `api/schemas/domain-activity.schema.json` and `api/schemas/domain-heart.schema.json`. A new chart type needs a new major version, because the six block types are a closed list: `scatter`, `line`, `heatmap`, `bars`, `stacked`, and `columns`. There is no table block. The optional top-level `domains` object is not a block. It carries factual data for the personal hub, starting with `domains.sleep` ([ADR 0019](adr/0019-personal-hub-factual-metrics.md)). Clients that do not know it ignore it.

`domains.activity` ([ADR 0021](adr/0021-personal-hub-activity-stress.md)) carries up to 90 calendar days, one entry per day without a gap, with `step_count`, `active_kcal`, `total_kcal`, `walking_equivalent_m` (an energy-equivalent distance, not distance walked), `low_min`, `medium_min`, `high_min`, `sedentary_min` and `non_wear_min`. A day without a reading is `null`. `partial_day` names the current day when it is the last one. These keys are optional and left out when the source is empty: `stress_min` and `recovery_min` with `stress_summary` (`restored`, `normal` or `stressful`, as Oura labels the day), `resilience_level` (`limited` to `exceptional`, as Oura gives it), `rest_mode_periods` (dates), and `class_5_min` with `class_step_min` and `class_start_min` for the latest 14 days. Stress is a daily summary only. There is no intraday stress series, and no Oura score is carried.

`domains.heart` ([ADR 0022](adr/0022-personal-hub-workouts-heart.md)) carries up to 90 calendar days of awake heart rate as `hr_min_bpm`, `hr_max_bpm` and `hr_avg_awake_bpm`, bucketed on the calendar day of America/Mexico_City. A day with no awake sample is `null`. Optional keys, left out when the source is empty: `workouts` and `sessions` for the latest 28 days, and `hr_5_min` with `hr_step_s` for the latest 14 days. An unrecorded interval in the curve is `null`. SpO2, heart health, tags and ring data are not in this snapshot.

## What the device may keep

Only the latest snapshot and the app session. Android keeps the snapshot in app-private storage and the session token in secure storage, with no cloud backup. The PWA caches the snapshot and nothing else. Sign-out and disconnect clear that cache. The device never stores an Oura token or the Oura client secret.

## Fixtures

`tests/fixtures/api/` holds synthetic payloads from `tests/generate_api_fixtures.py`, seed 20261201. They are not a personal series. `detail_derived.json`, `detail_derived_early.json`, `detail_long_90.json`, and `detail_sparse.json` carry the optional detail keys. `associations_long.json` and `associations_unusual.json` carry long outcome and exposure labels, outcome keys without a label, and blank labels, to exercise the Android layout. The other files in that directory do not.

## Optional detail keys

These keys are optional inside schema version 1. A client ignores a key it does not know. When a key is absent, the client keeps the drawing it already had and does not invent the value. The detail draws the trend keys when they are present: the smoothed line, the hold band, the base band, the running total, the weekday summary, and the scatter anchor. It does not call the network.

`generated_at` is an ISO 8601 timestamp with a numeric offset. The producer sets it. A client can use it later to say how old a stale snapshot is. Without it, that text stays the existing stale label.

`ranges` maps a block id to a strictly ascending list of integers of at least 1. Those are the window lengths the producer can serve for that block. The client does not request another window in this step.

`title`, `unit`, and `caption` are display strings on any block. A caption number has to appear in that block's numeric fields or in `n`. The Weight block may carry `source` with the label `Oura profile` when the reading comes from the profile weight (ADR 0022).

### Line

`base_low` and `base_high` are a descriptive band. `oura_lab.brief.derived.base_band` computes them. The center is the median of the present values. The half width is 1.4826 times the median absolute deviation of those values, and it is never below a floor the caller passes in. Both keys are omitted when fewer than 14 values are present, and when one is present the other is present and `base_low` is below `base_high`. The band is not a test and it says nothing about cause. The fatigue hero uses `hold_low` and `hold_high` instead, so a second line block carries the base band. The fixture floor is 0.05. That floor is the caller's choice, not a new universal constant.

`ewma` is aligned with `days`. `aligned_ewma` computes it. A missing night stays missing. Absent, the client does not draw a smoothed line.

`regime` is `{dir, i}` or null. `dir` is `up` or `down`, and `i` is an index into `days`. The contract carries it. The design does not draw it. Fixtures call `cusum_shift` on the present values and use that onset as `i`. When `cusum_shift` returns nothing, the key is omitted.

`hold_low`, `hold_high`, and `modes` describe the hold band and one zone per night. `modes` entries are `push`, `hold`, `recover`, or null. `day_mode` uses the same edges as the verdict: recover at or above 0.75, or an adverse night, and push at or below -0.5. Absent, the client keeps the fixed hold band it already draws.

### Columns

`stress_min`, `recovery_min`, and `cumulative` are aligned with `days`. Each entry is a number or null. `cumulative_sum` computes the running total. A missing night keeps the previous total, and leading missing nights stay null. Fixtures take the three series from `stress_balance`. Balance is recovery minutes minus stress minutes, and a missing night stays missing in all three.

`weekday_mean` has 7 numbers or null. `weekday_n` has 7 integers. Index 0 is Monday and index 6 is Sunday, the same numbering as the engine. `weekday_mean_and_n` computes them from the block's `days`. A client shows the weekday and running-total tiles only for the window those keys were computed for. A null mean means that weekday had no present values.

### Scatter

`anchor_day` and `anchor_kg` are the last present point of the Theil-Sen line. `theil_sen_anchor` computes them. When both are present, the slope line passes through that point. When they are absent, the line still passes through the mean of the points.

`ci_level` is the interval level, greater than 0 and less than 1. The weight slope uses `WEIGHT_CI_LEVEL`, 0.80, the 10th to 90th percentile. Absent, the client prints no level.

`source` is an optional label on the Weight block. When the warehouse holds a profile weight, the producer sets it to `Oura profile`. Absent, the client prints no source.

### Stacked

Each series may carry `label` and `unit`. `total` is aligned with `days`. `stacked_total` sums the present band values for each night. `ramp_order` is a permutation of the series `name` values. Absent `total` means the client does not invent a range share.

### Bars

`ci_level` on a forest block is `FOREST_CI_LEVEL`, 0.90, the 5th to 95th percentile of the bootstrap. `window_start` and `window_end` are the first and last day of the block, from `window_dates`. Each test may carry `exposure_label` and `outcome_label`. Absent, the client prints no level and keeps the current labels.

### Heatmap

`labels` maps a series id to a display string. `window_days` is the integer length of the window. Absent, the client keeps the current names.

## One block

`GET /v1/blocks/{id}` takes an optional `days` query and returns one chart block. The errors are 401, 403, and 404. The path does not name a user. The contract describes the operation. The Android shell does not call it.
