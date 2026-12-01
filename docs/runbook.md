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
