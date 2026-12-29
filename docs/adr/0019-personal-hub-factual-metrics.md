# 0019. Personal hub: factual Oura metrics in the Android snapshot

- Status: Accepted
- Date: 2026-12-29

## Context

[ADR 0004](0004-brief-validator-and-private-rules.md) and [ADR 0011](0011-phase-7-platform-and-api-contract.md) say the clients never show what the Oura app already shows, and [ADR 0017](0017-detail-contract-additions.md) says a finding is not relaxed because an app shows a similar number. Those rules fit the daily brief, whose job is to say something the Oura app does not.

On 2026-12-29 I decided to grow the Android app, step by step, into a personal hub for my own ring data, so I can use it as my one place to read my sleep, and later my recovery and activity, without opening the Oura app. The backend already syncs the `daily` scope, which includes the `sleep` and `sleep_time` collections. The hub needs the facts themselves: how long I slept, when I went to bed and woke, the stages, the latency, the efficiency, the naps, the night as a hypnogram, and the bedtime window Oura reports.

The brief pipeline on my machine does not change, and it keeps every rule it has.

## Decision

The v1 snapshot may carry an optional top-level `domains` object. It is additive inside v1: a client that does not know it ignores it, and the block list stays the closed list of six chart types in [docs/api.md](../api.md). A domain is raw factual data for one area of the hub, not a chart block. The first domain is `domains.sleep`, which has the id `sleep`, `n`, `early`, `days`, a title and a caption like any block, and these aligned arrays: `total_sleep_min`, `bedtime_start`, `bedtime_end`, `latency_min`, `efficiency_pct`, `deep_min`, `rem_min`, `light_min`, `awake_min`, `nap_count`, `nap_min`, `oura_window_start_min`, `oura_window_end_min`, and `hypnogram`.

- The window is the latest 90 valid nights. The night of a day is its longest `long_sleep` record, by the selection rule of the brief frame. Naps are the `sleep` and `late_nap` records the frame already counts.
- Bedtimes are ISO 8601 with the offset of the sync zone. The app shows the clock time it reads and never converts it to the phone's zone.
- `hypnogram` is the Oura 5 minute phase string of a night, where `1` is deep, `2` is light, `3` is REM, and `4` is awake. It is carried for the latest 28 nights only and is null for older ones, so they add about 3 KB. The sleep domain of a 90 night synthetic snapshot is about 16 KB, and the whole snapshot stays far below 150 KB.
- `oura_window_start_min` and `oura_window_end_min` are the bedtime window the Oura `sleep_time` collection reports for that day, in minutes from local midnight, negative before midnight. They are null when the collection is empty. The app labels them `Oura-reported window` and says nothing more about them.
- A missing value stays null. Nothing is replaced by zero. A day with no night is absent from the arrays.

`validate_snapshot` checks a domain. The key list of `domains.sleep` is closed in `HUB_DOMAIN_KEYS`, so no key can enter the hub without a change to that list. Arrays must align with `days`, values must be in range, clock values must carry an offset, and a hypnogram may use only the codes 1 to 4 and only for the latest 28 nights. The key rule of the brief validator keeps applying inside a domain: the Oura app field names in `DEFAULT_APP_METRICS` stay forbidden as keys, which is why the hub keys carry their unit (`efficiency_pct`, `total_sleep_min`). `block-common.schema.json` also forbids `sleep_score`, `readiness_score`, and `activity_score`. `validate_document`, which validates the daily brief, is unchanged, and so is `DEFAULT_APP_METRICS`.

These rules hold for the hub and for every later domain:

- Charts only. No table block, and no screen that reads as a grid of numbers.
- The app UI is in English.
- No medical advice and no causal language. A finding says "An association, not a cause." and states its `n`. An `n` below 14 is an early signal.
- No habit label and no private tag, in any file of this repository or in any snapshot.
- Proprietary Oura scores (sleep score, readiness score, activity score) stay out of the main view. If a later change shows one, it is labeled as Oura-reported and never drives a headline.

## Consequences

- The hub can show factual sleep numbers that the Oura app also shows. This amends the rule of ADR 0011 for the `domains` object only. The brief, the six chart blocks, and the associations and lags findings keep the old rule.
- Older Android builds ignore `domains` and keep working on the blocks.
- Later increments add one domain each, and each one needs its closed key list in the validator and its own schema file, in a pull request that names it.
- The snapshot grows by about 16 KB for 90 nights of sleep, hypnograms included. The test suite asserts a 150 KB budget.
- No OAuth scope and no AWS resource changes. The data is already synced.
- The hypnogram is a pattern of one night. It is not a diagnosis and the app says nothing about what it means for health.
