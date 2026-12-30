# 0020. Personal hub: night vitals in the Android snapshot

- Status: Accepted
- Date: 2026-12-30

## Context

[ADR 0019](0019-personal-hub-factual-metrics.md) opened the optional `domains` object with `domains.sleep`. The next area of the hub is recovery: how the body looked during the night. The warehouse already holds these facts under the existing `daily` scope. The `sleep` table has `average_hrv`, `lowest_heart_rate`, `average_breath`, and the two 5 minute series `heart_rate` and `hrv`. The `daily_readiness` table has `temperature_deviation` and `temperature_trend_deviation`. No new OAuth scope, no new table, and no new sync call are needed.

## Decision

`domains.night_vitals` is the second domain. It has the id `night_vitals`, `n`, `early`, `days`, a title and a caption like any block, and these aligned arrays: `average_hrv_ms`, `lowest_hr_bpm`, `average_breath`, `temperature_deviation_c`, and optionally `temperature_trend_deviation_c` and `lowest_hr_at`. It is built from the same primary night as `domains.sleep` (the longest `long_sleep` record of the day), so the two domains share `days`.

- Values are the stored facts, rounded for transport. A missing value is `null`. Nothing is replaced by zero. The domain is absent when no night has any of the four vitals.
- `lowest_hr_bpm` is the lowest heart rate Oura stored for the night. `lowest_hr_at` is the clock time, with the sync zone offset, of the first lowest sample of the 5 minute heart rate series. It is `null` when the series is not extractable. The app labels the number `Lowest during sleep` and says that the calculation may differ slightly from the Oura app.
- A personal range is carried per metric as `hrv_base_low` and `hrv_base_high`, `hr_base_low` and `hr_base_high`, `breath_base_low` and `breath_base_high`, and `temp_base_low` and `temp_base_high`. It is the first and third quartile of the carried nights of that metric. It exists only from 14 present values and is `null` before that. It describes where this person's own nights sit. It is not a clinical threshold and the app never calls a night good or bad against it. The names avoid the plain `base_low` key of the brief blocks, which has its own rules.
- `overnight_hr_bpm` and `overnight_hrv_ms` carry the 5 minute samples of a night, aligned with `overnight_start` (ISO 8601 with offset, the start of the stored series) and `overnight_step_s` (always 300). They are present for the latest 14 nights only and `null` for older ones. A sample is a whole number or `null`. A series whose interval is not 300 seconds, that is empty, longer than 288 samples, or out of range is not carried, and the sample is not repaired. The HRV series is carried only when it starts at the same time as the heart rate series, so the two curves share one axis.

`validate_snapshot` checks the domain. The key list is closed in `HUB_DOMAIN_KEYS["night_vitals"]`. Arrays align with `days`, values stay in range, a band is a pair with low below high and needs 14 present values in its series, and the overnight rules above hold. The Oura app field names in `DEFAULT_APP_METRICS` stay forbidden as keys, which is why the keys carry their unit. The schema is `api/schemas/domain-night-vitals.schema.json`.

The app rules of ADR 0019 hold: charts only, English UI, no medical advice, no causal language, an `n` on every finding, and an `n` below 14 is an early signal.

## Consequences

- The 90 night synthetic snapshot carries both domains in about 47 KB, of which the vitals are about 16 KB. The test suite asserts the 150 KB budget with both domains present, and a tighter 100 KB check on the committed fixture.
- Older Android builds ignore the domain. A snapshot without it, or with only some of the optional keys, stays valid, and the app shows `No reading` for a missing night.
- The producer reads two more columns of `sleep` and one of `daily_readiness` when they exist. A warehouse that lacks them leaves those keys out.
- The quartile band is a descriptive reference and shifts as the window moves. It is not preregistered and supports no claim.
- No OAuth scope, no AWS resource, and no brief pipeline change.
