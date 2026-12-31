# Runbook

## Local setup

Python is 3.13. I use uv, and I install dependencies from the lockfile:

```bash
uv sync --locked
```

Copy `.env.example` to `.env` and fill the values on the machine that runs the pipeline. `.env` is gitignored. The names are:

| Name | Required for sync | Meaning |
| --- | --- | --- |
| `OURA_CLIENT_ID` | yes | OAuth client id. Sync fails if it is empty. |
| `OURA_CLIENT_SECRET` | yes | OAuth client secret. Sync fails if it is empty. |
| `OURA_DATA_DIR` | yes | Directory outside this repository for the database, the token file, and the lock. |
| `OURA_TIMEZONE` | no | IANA timezone name. Empty means `UTC`. |
| `OURA_OVERLAP_DAYS` | no | Days before today included with today. Empty means 3, so the window is 4 calendar days. |
| `OURA_USER_AGENT` | no | `User-Agent` header. Empty means `oura-lab/<version>`. |
| `OURA_INCLUDE_PERSONAL_INFO` | no | Set to `true` to request `personal_info`. Empty means off. See [privacy](privacy.md). |
| `OURA_REDIRECT_URI` | no | Reserved for the OAuth authorization step. Sync does not read it. |
| `LLM_API_KEY` | no | Not used by sync. |
| `OURA_LAB_RULES_FILE` | no | Private JSON file of extra validator rules. A missing file is not an error. See [privacy](privacy.md). |
| `OURA_LAB_ANALYTICS_FILE` | for `brief` | Private JSON file of sleep targets. A missing file is an error for `brief`. See [privacy](privacy.md). |

Set `OURA_DATA_DIR` to a directory outside this repository. I do not record the real path in git. On a system that supports Unix permissions, sync creates that directory as mode `0700` and the database, its WAL file, and `tokens.json` as mode `0600`.

## Sync

Paths and field names follow the Oura API v2 OpenAPI document `openapi-1.43.json`. The documented rate limit is 5000 requests per 5 minutes. Date windows stay under that limit, so sync does not add a second limiter.

Put a token file at `tokens.json` inside `OURA_DATA_DIR` before the first sync. It must contain `access_token`, `refresh_token`, and `expires_at` (Unix seconds). Oura refresh tokens are single use. After a refresh, sync writes the new pair with a temporary file in that directory, an fsync, and a replace, before it uses the new access token. `expires_at` is stored 60 seconds before the server expiry. Sync refreshes only when the access token is expired, or once after a 401 whose body does not mention a scope and does not say "not authorized access".

The database file is `oura.duckdb` in the same directory. A lock file, `sync.lock`, stops a second sync. The second process exits with `another sync is already running`.

Incremental sync pulls today plus the previous N days in `OURA_TIMEZONE`. N is `OURA_OVERLAP_DAYS` and defaults to 3, so the default window is 4 calendar days:

```bash
uv run oura-lab sync
```

Backfill pulls from `2018-01-01` through today. For heart rate and ring battery level, a backfill starts at the earliest day already stored in the daily tables when one exists:

```bash
uv run oura-lab sync --backfill
```

Date collections are requested in chunks of at most 90 days. `end_date` is the day after the last wanted day. Heart rate style collections use chunks of at most 30 days and ISO datetimes at midnight in the configured timezone. A 401, 403, or 404 on the first page of a collection is recorded as `skip_<code>` and the run continues. Local `personal_info` is not requested unless `OURA_INCLUDE_PERSONAL_INFO` is true. The cloud sync job requests it and keeps only weight. Newly granted collections stay inside a 90 day window (ADR 0022).

Exit codes: 0 when the run finishes, 1 when the lock is held, 2 when configuration is missing, 3 when the token file or the database schema cannot be used. Sync does not print the client id, the client secret, or token values.

## One-time backfill

I run the backfill once, from a checkout, with `OURA_DATA_DIR` set and `tokens.json` already in that directory. The token file stays outside this repository.

```bash
uv run oura-lab sync --backfill
```

The pull starts at `2018-01-01`. Heart rate and ring battery level start at the earliest day already stored when one exists. A 429 is retried. The client waits for `Retry-After` when that header is a number of seconds or an HTTP date, and otherwise uses its backoff, up to 8 attempts. The documented rate limit is 5000 requests per 5 minutes. Date windows are at most 90 days and heart-rate windows at most 30 days, which keeps a backfill under that limit, so sync does not add a second limiter. I run one sync at a time. The refresh token is single use, and a second sync would invalidate it. The process lock also refuses a second sync.

After it finishes I read coverage. Counts and dates only:

```bash
uv run oura-lab coverage
uv run oura-lab coverage --json
```

Exit codes: 0 a report, 2 configuration, 3 the database is missing or the schema cannot be read. Each collection line has the row count, the first day, the last day, the missing days inside that span, and freshness (days from the last day to today). A gap is a missing calendar day. Nothing is filled in. A table with no day grain, or with no dated rows, has null bounds and a null gap list. `sync_log` is a separate line. Datetime collections (`heartrate`, `ring_battery_level`) use `timestamp`. Date collections use `day`, or `start_day` when that is the day column (`enhanced_tag`, `rest_mode_period`).

If the account has no history before mid-November 2026, the first day in the report is whenever the rows actually start. Days before that first day are not gaps. I treat the backfill as closed.

## Raw records and the overlap window

Every collection table stores the original JSON in `raw`, plus the typed columns and `synced_at`. I can rebuild those typed columns from `raw` without downloading the history again.

The incremental window is today plus the previous N days. N is `OURA_OVERLAP_DAYS`. The default in `src/oura_lab/config.py` is 3, so the window is 4 calendar days. I set `OURA_OVERLAP_DAYS` when I want a wider overlap because recent days can still change.

## Context view

`v_daily` is not in this package. `oura-lab context` builds `v_context`, one row per day from private JSON outside the repo, joined on `day`. The schemas and the synthetic examples are in [context.md](context.md). `OURA_LAB_CONTEXT_DIR` names that directory. Exit codes: 0 the view was written, 2 a context file is invalid, 3 the database is missing or cannot be written.

## Statistics

`src/oura_lab/stats.py` is pure Python and uses the standard library only. Missing values (`None` or NaN) are dropped and are never treated as zero. Each result includes `n`, the count that remains.

- `pearson` returns the correlation of the complete pairs. It is undefined below 2 pairs or when either series is constant.
- `spearman` returns the rank correlation, with average ranks for ties, and a two-sided permutation p-value. The seed is an argument. The p-value is `(count + 1) / (n_perm + 1)`. It is omitted when `n` is below 3 or the coefficient is undefined.
- `hedges_g` returns Hedges' g for mean(a) minus mean(b) and a normal confidence interval. The default quantile is 1.96. It is undefined when either group has fewer than 2 values or the pooled variance is 0.
- `benjamini_hochberg` returns a rejection mask. A missing p-value is not rejected and is not counted.
- `theil_sen` returns the median pairwise slope and the median intercept.
- `ewma` smooths the present values. The first present value is the first output.

## Validate a brief

```bash
uv run oura-lab validate <brief.json>
uv run oura-lab lint-canvas <file>
```

Both commands are read-only. `validate` prints `ok` when the brief passes. Exit codes for both commands: 0 valid, 1 a rule failed, 2 the file cannot be read. For `validate`, exit 2 is also used when `OURA_LAB_RULES_FILE` points at a file that exists but is not usable. A missing rules file is not an error.

The brief is one JSON object:

| Key | Contents |
| --- | --- |
| `meta` | `slot` (non-empty string) and `quiet` (boolean). |
| `verdict` | `mode` is `push`, `hold`, or `recover`. `line` is a string of at most 140 characters. |
| `registry` | Chart entries. Each has `id`, `cls`, `metric`, integer `n` of at least 1, and boolean `early`. |
| `c` | Content blocks. A block may carry `n` and `early` plus other data fields. |
| `angles` | At most 2. None when `meta.quiet` is true. Each has `fingerprint`, `title`, `takeaway`, and `caveat`. |
| `chat` | 2 strings, or 1 string when `meta.quiet` is true. |
| `candidates` | A separate list. Each has `fingerprint`, numeric `novelty`, `evidence`, and `summary`. |

`cls` must be one of `trend`, `derived`, `balance`, `forecast`, `effect`, `correlation`, `dose_phase`, `experiment`. `n` below 14 requires `early` to be true, on a chart and on any block that carries `n`. An angle fingerprint must match one candidate, must not repeat, and must not have `novelty` equal to 0. Title, takeaway, and caveat are required.

Other rules:

- No key named `table`, `tables`, `headers`, `thead`, or `tbody`.
- No key or chart metric in the default app-metric set. That set is the daily fields already shown by the Oura app, taken from the endpoint columns in `src/oura_lab/endpoints.py`. A caller can replace the set.
- Numbers in an angle or a chat line, other than the integers 0, 1, 2, and 3 and clock times, must appear in the brief data or in candidate evidence within 0.05.
- Causal phrases are rejected: `causes`, `caused`, `because of`, `thanks to`.
- A generic pattern rejects a suggestion to change a dose or a medication. The pattern does not name a product.
- Sensitive labels are rejected only when the private rules file supplies them.
- Typographic long dashes are rejected.
- The serialized line `const DATA = <json> as unknown as Brief;` is at most 32000 bytes.

`lint-canvas` requires exactly one line shaped `const DATA = ... as unknown as Brief;`. It rejects `Table`, `Properties`, and `Metrics` imports or elements, and it rejects typographic long dashes.

A synthetic example that passes is `tests/fixtures/synthetic_valid_brief.json`. It is invented. It is not a measurement.

## Build a brief

```bash
uv run oura-lab brief --out <brief.json>
```

The command reads `oura.duckdb` inside `OURA_DATA_DIR` and writes one JSON brief to the path you pass. It opens the database read-only. It does not sync, it does not write a log into the warehouse, and it does not call a model or the network. It does not read `OURA_CLIENT_ID` or `OURA_CLIENT_SECRET`. The timezone is `OURA_TIMEZONE`, and an empty value means `UTC`.

`OURA_LAB_ANALYTICS_FILE` is required. A placeholder file looks like this:

```json
{
  "weekday_sleep_target_hours": 8.0,
  "weekend_sleep_target_hours": 8.0
}
```

Those numbers are examples. Optional `mad_floors` overrides the generic robust-z floors (`hrv` 2, `rhr_min` 1, `readiness` 3, `temp` 0.2, and the same kind of floor for night hours, total hours, latency, stress minutes, recovery minutes, and bedtime). Optional `protocol_path` and `correction_notes_path` point at other private JSON files. An empty string omits that file.

Optional inference keys, also private:

- `late_habit_hour` (default 15) and `long_nap_hours` (default 0.75).
- `tag_names`: tag code to an English display name. A code that starts with `tag_generic_` can fall back to a short name taken from the code. Other codes that are not in the map and do not start with `tag_` are skipped.
- `sensitive_tag_codes`: those tags are pooled as "Private habit" and are never labelled by name.
- `late_window_codes`: codes that also count a late exposure at or after `late_habit_hour`.
- `scheduled_cycle`: `weekday` (0 is Monday), `hour`, `steps` of `{from, amount}`, and optional `tag_code` or `comment_pattern`. The comment pattern is a case-insensitive substring. Amounts are configuration levels.
- `named_periods`: `{id, end}` pairs for a pre/post count.
- `usable_variance`: `false` adds a short note that calendar load has no usable variance. The brief does not read calendar content.
- `forecast_log_path`, `weight_log_path`, and `state_path`: private files outside this repository. The forecast log is a CSV written only when the path is set. The weight log is read, not written. A missing state file means no fingerprint has been shown. Unknown keys are rejected.

The frame uses `sleep`, `daily_readiness`, `daily_activity`, `daily_stress`, and `ring_configuration`. A missing measurement stays missing. The main night is the longest `long_sleep` on an Oura day. A nap is a `sleep` or `late_nap` row whose local start hour is in `[8, 20)` and whose duration is at least 0.1 hours. A night under 3 hours is not in the analytic sample. A night on the ring setup date is not in it either. Today is not a complete day, so today's activity and stress stay missing. A `steps` value of 0 also leaves the activity fields missing. The command needs at least 5 valid nights.

From those nights it computes a robust z-score (median and MAD, with a floor), a three-day mean of sleep shortfall against the configured target, a fatigue index, an EWMA of that index, and a two-sided CUSUM. A point with an absolute z-score above 2 is an anomaly. The verdict is `recover`, `push`, or `hold` from the latest fatigue value and any adverse anomaly. The line is one sentence of at most 140 characters. It describes the latest night against the baseline. It is not medical advice.

`meta.quiet` is true only for a hold with no anomaly on the last night (`|z| > 2`, either direction), no CUSUM regime, and no strong habit or lag result. A result is strong when its Benjamini-Hochberg q-value is below 0.2, or when `p < 0.01` and `n >= 8`. The CUSUM onset stays at the index where that side last left zero. A quiet brief has one chat line and no angles. Any other brief has two chat lines: the verdict, then the top candidate summary, or an active-experiment line when there is no candidate, or a line that no change stands outside the baseline. Angles stay empty. Candidates carry `fingerprint`, `novelty`, `evidence`, and `summary`. Evidence includes integer `n`. A candidate shown fewer than five days ago, with `n` grown by fewer than three, has novelty 0. The same run key stays at 1.

Forecasts cover readiness and night HRV when at least six values exist, plus total sleep by weekday and weekend. Each fan reports its in-sample error and the error of a naive mean. Habit contrasts use a permutation test and a bootstrap interval, not the normal interval from `hedges_g`. Lag cells use Spearman with 1000 permutations and seed 7. Both families report q-values. The forest and lag-map charts stay `early: true`. A configured cycle and a weight series are omitted when they are not configured. Profile weight uses `weight` and `synced_at` only. The profile date is the sync day. The command does not read `email`.

Sleep balance is the gap between total sleep and the weekday or weekend target, plus a cumulative sum. Regularity reports bedtime and wake spread and social jet lag. The regularity block also includes `days`, ISO dates for the valid nights, oldest first, aligned with `bed_min` and `wake_min`. When a protocol file is set, the brief scores nap adherence from that file's hour window and duration bounds. The block does not depend on the protocol title.

Every chart and block reports `n`. When `n` is below 14, `early` is true. The experiment chart stays `early: true`.

After writing the file, the command runs the same validator as `oura-lab validate`. Exit codes: 0 the brief is valid, 1 validation failed, 2 configuration or the output path, 3 the warehouse cannot produce a brief.

## Stamp a canvas

```bash
uv run oura-lab canvas --from <brief.json> --out <file>
uv run oura-lab lint-canvas <file>
```

The command reads the brief and the template, replaces the single line `const DATA = {} as unknown as Brief;` with the serialized brief, and writes the file only when the brief passes validation and the stamped text passes `lint-canvas`. `--template` defaults to `canvas/brief.tsx` in the working directory. The chart contract is [chart_spec.md](chart_spec.md).

Exit codes: 0 the file was written, 1 the brief or the canvas failed a rule, 2 a file cannot be read or written. A missing `OURA_LAB_RULES_FILE` is not an error. A rules file that exists but cannot be used is exit 2.

The template is not typechecked in CI. `lint-canvas` does not parse TypeScript. Synthetic briefs that exercise the charts are `tests/fixtures/synthetic_brief_charts.json` and `tests/fixtures/synthetic_brief_quiet.json`.

## Cutover

The live path is still the private scripts. The short sequence is in [cutover.md](cutover.md). Nothing changes without my explicit OK, and the daily brief is never interrupted.

An optional protocol file uses this shape. The dates and the window are placeholders:

```json
{
  "id": "nap-window",
  "title": "Afternoon rest",
  "protocol": "A short nap inside a fixed hour window.",
  "start": "2024-06-01",
  "end": "2024-06-14",
  "adherence": {
    "start_from_hour": 13,
    "start_to_hour": 16,
    "min_h": 0.2,
    "max_h": 0.75
  }
}
```

Optional correction notes are a list of `{"day": "2024-06-04", "hours": 0.5}`. Hours move from awake time into the night, and they are capped by the awake time already stored. The example is invented.

## Checks

```bash
make lint
make format
make typecheck
make test
make check
```

`make check` runs the linter (including `ruff format --check`), mypy, and pytest. Pytest reports coverage for `oura_lab`. The tests under `tests/infra/` synthesize the stack, which needs Node on the path. They read no AWS credential and make no AWS call. The extra checks for the stack are in [docs/backend.md](backend.md).

## Secrets

I run secret scanning myself:

```bash
make secrets
```

The target runs gitleaks when the binary is installed, and it reads only this repository. It does not need an API token. If gitleaks is missing, the target prints a skip message and exits 0. CI runs the same scanner on every pull request and every push, over the full history, and fails when it finds a leak.

A coding agent does not handle real secret values and does not fill `.env`.

## Project rules and the cloud agent environment

`.cursor/rules/` holds short rules for coding agents. `.cursor/environment.json` holds the install command, which is `uv sync --locked` after uv is on `PATH`.

A change that only edits the rules comes from a `docs/` branch. A pull request that changes a command, the layout, behavior, the privacy boundary, or a phase status updates the rule that describes it in the same pull request. The long-form guide is [AGENTS.md](../AGENTS.md). A rule must stay consistent with that guide. I do not put secrets in either place.
