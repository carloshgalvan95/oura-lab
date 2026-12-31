# 0021. Personal hub: activity, stress and rest mode in the Android snapshot

- Status: Accepted
- Date: 2026-12-30

## Context

[ADR 0019](0019-personal-hub-factual-metrics.md) and [ADR 0020](0020-personal-hub-night-vitals.md) added `domains.sleep` and `domains.night_vitals`. The third area of the hub is the day: how much the person moved, how the day summary reads, and which days were rest mode days. The warehouse already holds these facts under the existing `daily` scope. The `daily_activity` table has `steps`, `active_calories`, `total_calories`, `equivalent_walking_distance`, the three intensity times, `sedentary_time`, `non_wear_time` and the 5 minute `class_5_min` string. The `daily_stress` table has `day_summary`, `stress_high` and `recovery_high`. The `daily_resilience` table has `level`. The `rest_mode_period` table has `start_day` and `end_day`. No new OAuth scope, no new table, and no new sync call are needed.

The open choice was one domain or two: `domains.activity` carrying stress, or a sibling `domains.stress`.

## Decision

One domain, `domains.activity`, with the id `activity`. Stress, resilience and rest mode are optional parts of it, not separate domains.

- Activity, stress and resilience are all one value per calendar day, so they share one `days` axis. A sibling domain would repeat `days`, the partial day rule and the early signal rule, and the app would need a second pairing step for every card that shows both. One closed key list, one schema and one validator function cover the whole block.
- The block follows ADR 0019 and ADR 0020: `n`, `early`, `days`, a title and a caption, and aligned arrays whose keys carry their unit so that the Oura app field names in `DEFAULT_APP_METRICS` stay forbidden. A missing value is `null`, never zero.
- `days` is 90 calendar days at most, one entry per day without a gap, from the first to the last day that has a step count. A day with no step count is a `null` entry. A stored step count of 0 is treated as no reading, the same rule the brief frame applies, so a day without the ring is not drawn as an empty day. When the last day is the current local date, `partial_day` names it and the app marks it as in progress and leaves it out of every mean and every week comparison. Because the window ends today and the sync runs after a night, a snapshot normally carries 89 or 90 days.
- Activity, required when the block exists: `step_count`, `active_kcal`, `total_kcal`, `walking_equivalent_m`, `low_min`, `medium_min`, `high_min`, `sedentary_min` and `non_wear_min`. Times are minutes rounded to one decimal. `walking_equivalent_m` is the equivalent walking distance Oura reports. It is an energy-equivalent distance derived from active calories, not distance actually walked, and the app labels it that way. The domain is absent when no day has a step count.
- Stress, optional: `stress_min` and `recovery_min` reuse the minutes the brief frame already computes for the existing `stress_balance` block, from `stress_high` and `recovery_high`. `stress_summary` is the label Oura gives the day: `restored`, `normal` or `stressful`. Any other value is `null`. A day the frame does not count as usable carries none of the three. This is a daily summary only. There is no intraday stress series, heart rate is never presented as stress, and the app says so: "Oura provides a daily summary, not an intraday stress curve."
- Resilience, optional: `resilience_level` is the level Oura gives the day: `limited`, `adequate`, `solid`, `strong` or `exceptional`. Any other value is `null`. It is attributed to Oura and never rated by the app. No Oura score is carried: not the activity score, not a stress score and not the resilience contributors.
- Rest mode, optional: `rest_mode_periods` is a list of `{start, end}` dates, at most 20, for periods that touch the window. An open period has a `null` end. The app shades those days behind the charts. With zero periods the key is left out and nothing is shaded.
- Day curve, optional: `class_5_min` carries the 5 minute activity class string for the latest 14 days and `null` for older ones, with `class_step_min` (5) and `class_start_min` (240, the minutes after local midnight at which the stored string starts). A class is one character from `0` to `5`: not worn, resting, inactive, low, medium, high. A string with another character, or longer than 288 steps, is not carried and is not repaired.
- Every part after the activity arrays is optional and left out of the object when the warehouse holds nothing for it. A missing table or column leaves that part out and is not an error. The app hides the Stress card and filter, the resilience line, the rest mode shade and the day curve when their part is absent, and hides the whole Activity row and filter when the block is absent.

`validate_snapshot` checks the domain. The key list is closed in `HUB_DOMAIN_KEYS["activity"]`. `days` are contiguous, arrays align with them, `partial_day` is the last day, values stay in range and are whole where they must be, labels come from the two closed lists, rest mode periods are ordered dates, and the day curve rules above hold. The schema is `api/schemas/domain-activity.schema.json`.

The app rules of ADR 0019 hold: charts only, English UI, no medical advice, no causal language, an `n` on every finding, and an `n` below 14 is an early signal. The weekday patterns of Highlights are descriptive means with their `n` under each weekday, not findings.

## Consequences

- The committed 90 day fixture `detail_long_90.json` is 59,944 bytes compact, of which `domains.activity` is 12,855 bytes. `normal_day.json` is 29,585 bytes compact, of which `domains.activity` is 6,951 bytes. A 90 day snapshot built from a synthetic warehouse with all four sources and a day curve for 14 days is 73,078 bytes, of which `domains.activity` is 12,797 bytes and the day curve alone is 4,450 bytes. The test suite asserts the 150 KB budget with all three domains present, and a 20 KB limit on the activity domain.
- The 5 minute curve stays at 14 days because it is the one large part of the block. At 14 days it fits with a wide margin. Carrying it for the whole window would add roughly 28 KB and is not needed for any chart.
- Older Android builds ignore the domain. A snapshot without it, or with only some of the optional keys, stays valid.
- The producer reads four tables under the `daily` scope and more columns of `daily_activity` than before. A warehouse without them leaves those parts out.
- Rest mode and the Oura labels are Oura's own words. The app shows them and does not interpret them.
- No OAuth scope, no AWS resource, no workouts, no all-day heart rate and no brief pipeline change.
