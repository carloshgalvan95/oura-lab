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

Date collections are requested in chunks of at most 90 days. `end_date` is the day after the last wanted day. Heart rate style collections use chunks of at most 30 days and ISO datetimes at midnight in the configured timezone. A 401, 403, or 404 on the first page of a collection is recorded as `skip_<code>` and the run continues. `personal_info` is not requested unless `OURA_INCLUDE_PERSONAL_INFO` is true.

Exit codes: 0 when the run finishes, 1 when the lock is held, 2 when configuration is missing, 3 when the token file or the database schema cannot be used. Sync does not print the client id, the client secret, or token values.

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

## Checks

```bash
make lint
make format
make typecheck
make test
make check
```

`make check` runs the linter (including `ruff format --check`), mypy, and pytest. Pytest reports coverage for `oura_lab`.

## Secrets

I run secret scanning myself:

```bash
make secrets
```

The target runs gitleaks when the binary is installed, and it reads only this repository. It does not need an API token. If gitleaks is missing, the target prints a skip message and exits 0. CI runs the same scanner on every pull request and every push, over the full history, and fails when it finds a leak.

A coding agent does not handle real secret values and does not fill `.env`.

## Project rules and the cloud agent environment

`.cursor/rules/` holds short rules for coding agents. `.cursor/environment.json` holds the install command, which is `uv sync --locked` after uv is on `PATH`.

I change those files only in a pull request from a `docs/` branch. The long-form guide is [AGENTS.md](../AGENTS.md). A rule must stay consistent with that guide. I do not put secrets in either place.
