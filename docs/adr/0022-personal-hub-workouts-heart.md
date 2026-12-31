# 0022. Personal hub: workouts, sessions and daily heart rate

- Status: Accepted
- Date: 2026-12-31

## Context

[ADR 0019](0019-personal-hub-factual-metrics.md), [ADR 0020](0020-personal-hub-night-vitals.md) and [ADR 0021](0021-personal-hub-activity-stress.md) added `domains.sleep`, `domains.night_vitals` and `domains.activity`. Those three domains read only the `daily` scope already synced. The next area of the hub is the day as it was lived: workouts, guided and unguided sessions, and the awake heart rate range. Those facts are not in the warehouse today. Workouts need the `workout` scope, sessions the `session` scope, and the 5 minute heart rate series the `heartrate` scope. Profile weight needs the `personal` scope.

[ADR 0013](0013-phase-7-privacy-boundary-and-multi-user.md) says I request only the scopes the shipped charts need. A later increment (PR E) will show SpO2, heart health, tags and the ring. Asking for those scopes now, and again later, would force a second Oura reconnect.

The open choices were one domain or two, whether to carry the 5 minute day curve, and whether to request the later scopes in the same reconnect.

## Decision

One domain, `domains.heart`, with the id `heart`. Workouts, sessions and the daily awake heart rate share one window, so they share one closed key list, one schema and one validator function. A sibling `domains.workouts` would repeat `days` and the pairing step for every card that shows both a workout and the heart rate of that day.

- The block follows ADR 0019 to ADR 0021: `n`, `early`, `days`, a title and a caption, and aligned arrays whose keys carry their unit so that the Oura app field names in `DEFAULT_APP_METRICS` stay forbidden. A missing value is `null`, never zero.
- `days` is 90 calendar days at most, one entry per day without a gap, from the first to the last day that has an awake heart rate reading, a workout or a session. A day with none of those is a `null` entry in the heart rate arrays. The domain is absent when the warehouse holds none of the three sources.
- Daily heart rate, required when any awake sample exists: `hr_min_bpm`, `hr_max_bpm` and `hr_avg_awake_bpm`. They are the minimum, maximum and mean of samples whose `source` is `awake`, bucketed on the calendar day of America/Mexico_City. Sleep, workout and rest samples stay out of the daily range. A day with no awake sample is `null`.
- Workouts, optional: `workouts` is a list of `{day, activity, duration_min, intensity, kcal, start, end}` for the latest 28 days. `activity` is the type Oura reports. `intensity` is `easy`, `moderate` or `hard` when Oura gives one of those, otherwise `null`. `kcal` is `null` when Oura reports no calories. `start` and `end` are ISO 8601 with an offset, so the day curve can mark the segment. Duration is minutes rounded to one decimal, from those timestamps. At most 80 workouts are carried.
- Sessions, optional: `sessions` is a list of `{day, session_type, duration_min, start}` for the latest 28 days. `session_type` is the type Oura reports. `start` is ISO 8601 with an offset. At most 80 sessions are carried.
- Day curve, optional: `hr_5_min` carries the 5 minute awake-and-workout heart rate of the latest 14 days, bucketed in America/Mexico_City, and `null` for older days. `hr_step_s` is 300. An unrecorded interval stays `null`. A series longer than 288 samples is not carried and is not repaired. Heart rate during a workout is the same curve, with the workout start and end marking the segment. A separate workout series is not carried.
- Profile weight stays on the existing Weight card. When the warehouse holds a profile weight, the card labels the source `Oura profile`. The producer reads only `weight` and the sync day. Age, height, biological sex and email are dropped before storage and never enter a snapshot, a log or a screen.

`validate_snapshot` checks the domain. The key list is closed in `HUB_DOMAIN_KEYS["heart"]`. `days` are contiguous, arrays align with them, values stay in range, workout and session objects have a closed key list, and the day curve rules above hold. The schema is `api/schemas/domain-heart.schema.json`.

The app rules of ADR 0019 hold: charts only, English UI, no medical advice, no causal language, an `n` on every finding, and an `n` below 14 is an early signal.

### Scopes and the dated exception to ADR 0013

On 2026-12-31 I decided one Oura reconnect that requests every scope this increment and the later SpO2, heart health, tags and ring increment need, plus `personal`:

`daily heartrate workout session tag spo2 heart_health personal ring_configuration`

- `email` is not requested.
- `stress` is not a separate Oura scope. Daily stress already arrives under `daily`.
- `ring_configuration` is listed in the Oura API v2 docs as its own scope, and the later increment reads the ring, so it is requested now.
- Data for SpO2, heart health, tags and the ring is requested and may be stored in the warehouse by the existing skip-on-403 sync. It is not read into the snapshot and not shown until that later increment ships.

This is an explicit, dated exception to the ADR 0013 rule that I request only the scopes the shipped charts need. The reason is to avoid a second reconnect. Consent text version `v2` names the new data types. A new version pauses reads and sync until it is accepted. An older APK that still shows `v1` gets 409.

If a scope is declined, the existing 401, 403 and 404 skip stays in force: that collection is skipped, the rest of the sync continues, and the app hides the domain or card whose source is missing.

The first pull of each newly granted collection is bounded to 90 days and chunked (90 days for date collections, 30 days for heart rate). A later run fills any remaining gap inside that window. Upserts are idempotent, so a run that stops mid-window resumes on the next run. The local CLI `backfill` of the original `daily` collections is unchanged.

The default scopes live in `infra/oura_lab_backend/config.py`. The deploy workflow does not pass `oura_scopes`, so changing the default is enough and stays covered by the infra tests.

## Consequences

- The snapshot grows by the heart domain. The 5 minute curve stays at 14 days because it is the one large part of the block. The test suite asserts the 150 KB budget with all four domains present.
- Older Android builds ignore the domain. A snapshot without it, or with only some of the optional keys, stays valid.
- The producer reads `heartrate`, `workout`, `session` and, when present, `personal_info.weight`. A missing table or a declined scope leaves that part out and is not an error.
- PR E data is not in this snapshot. Webhooks, the daily brief pipeline and phase 6 stay out.
- Rollout: deploy the backend, install the APK that shows consent `v2`, accept the new consent, then reconnect Oura so the token carries the new scopes.
