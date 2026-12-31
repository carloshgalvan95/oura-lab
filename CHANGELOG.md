# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- An optional `domains.heart` block in the v1 snapshot with up to 90 days of awake heart rate range, 28 days of workouts and sessions, and a 5 minute day curve for the latest 14 days (ADR 0022). The Android hub gets Heart rate and Workouts tiles on Today, a last relaxation session on Nights, a Workouts filter in Highlights, and Heart rate and Workouts details. Consent text `v2` and one Oura reconnect request the scopes for this increment and the later SpO2, heart health, tags and ring increment. Profile weight is kept; age, height, biological sex and email are dropped.
- An optional `domains.activity` block in the v1 snapshot with up to 90 calendar days of steps, calories, an energy-equivalent distance and minutes by intensity, and optionally Oura's daily stress summary with stress and recovery minutes, the resilience level, rest mode periods, and a 5 minute activity class for the latest 14 days (ADR 0021). The current day is marked `partial`. There is no intraday stress series. The Android hub gets Activity and Stress tiles on Today, a context strip of the day before on Nights, Activity and Stress filters in Highlights with weekday patterns, and an Activity detail and a Stress detail.
- An optional `domains.night_vitals` block in the v1 snapshot with overnight HRV, lowest night heart rate, breathing and temperature deviation, a personal band from 14 nights, and 5 minute overnight series for the latest 14 nights (ADR 0020). The Android hub gets HRV, Night HR and Temperature tiles, overnight curves on Nights, a Heart & recovery filter in Highlights, and a Night vitals detail.

### Changed

- The Android Story feed gets a visual craft pass. Dark cards carry a 1 dp specular rim and a recessed well with an inner top shadow, and light cards a two-layer warm shadow. The recovery mean and the weight trend sit on a moss wash. The hold band has dashed edges, no-reading marks use a darker `no-reading` token, and calibration stones are moss. The recovery and weight readouts are a zone chip and a trend pill. The Today title carries the enso mark, and the four nav icons share one stroke. Tokens live in `design/tools/palette.py` and `design/tools/build_tokens.py`.
- The Android shell crossfades between tabs, eases the day strip with the stone spring, scales interactive cards by 0.985 on press, and plays a feed entrance once per screen. A notice for offline or a returned Oura action shows above the bar on every screen. Delete everything is clay, and the loading skeleton keeps the bar clearance.
- Chart scrub reads a tap on lift, follows a horizontal drag or a held press, and leaves a vertical drag to the parent scroll. Filter chips, range pills, the theme selector, the 7 day strip, and the calendar expose `selected`. The axis margin and the zone bar height follow the system font size. The recovery chart caches its curve, and card shadows cache their paints.
- The sync job runs an initial `backfill` for a user who has no stored warehouse yet, so a new user gets a historical baseline instead of the last 4 days. Later runs stay `incremental`. The payload accepts an optional `"mode"` of `"incremental"` or `"backfill"` that overrides this choice. Any other value returns `invalid_input` before the lease is taken.
- `.github/workflows/deploy.yml` is enabled for `prod` as well as `dev` (step 7g). The dev-only job condition is removed, and the required reviewers of the `prod` GitHub environment gate production deployments. The optional environment variables `SYNC_SUBS` and `SCHEDULE_ENABLED` are passed as the CDK context `sync_subs` and `schedule_enabled` only when they are not empty.
- The sync image no longer carries a snapshot fixture, and the stack no longer sets `OURA_LAB_SNAPSHOT_FIXTURE`.
- The pull request guard skips the template section check for pull requests authored by `dependabot[bot]` from a `dependabot/` branch. Title, branch, commit, and trailer checks still apply.
- The hero detail title stays the verdict. A caption that only repeats n is not shown on the hero.
- Range share is one horizontal stacked bar in the band ramp, with the label and percent on each segment.
- The line footnote says the line is a smoothed average when `ewma` is drawn, and the 7-night mean when that mean is drawn. The hero note says at or above 0.75 and at or below -0.5.
- Fixture `stress_min`, `recovery_min`, and `balance` come from `stress_balance`. Balance is recovery minutes minus stress minutes.
- Fixture `regime` comes from `cusum_shift` on the present values. When that returns nothing, the key is omitted.
- `oura-lab context` accepts tag codes up to 32 characters, stores a UUID-shaped code as a short `custom-` alias, stores a tag that does not fit as `unnamed`, and can rename codes from `tag_labels.json`. It prints the unnamed count and not the tag value.
- The canvas template uses the host kit props: `Section` takes `heading`, `Page` requires `title`, and theme tokens are objects. CI still does not compile the template.
- An incremental sync covers today plus the previous N days. The default of 3 is 4 calendar days.
- A 401 whose body mentions a scope does not refresh the single-use token.
- The project docs now say the sync core, the statistics helpers, the brief validator, the deterministic brief engine, and the chart template are present. The brief includes forecasts and habit inference.
- The regularity block includes `days`, ISO dates aligned with the bedtime and wake minute fields.
- A pull request that changes a command, the layout, behavior, the privacy boundary, or a phase status also updates README.md, AGENTS.md, and the rule that describes it.

### Added

- `oura_lab.brief.snapshot` and `WarehouseSnapshotBuilder`: the sync Lambda now builds the v1 snapshot from the user's warehouse instead of returning a fixture. It handles empty, sparse, and rich warehouses, reads no habit tags, validates before it returns, and is recorded in ADR 0018. `OURA_LAB_SNAPSHOT_BUILDER=fixture` keeps the synthetic fixture for wiring tests.
- A Cognito Hosted UI domain on the user pool, derived from the stack prefix and the account token, and a `CognitoDomain` stack output.
- Android live mode (step 7f-3). The manifest declares `INTERNET` and two deep links. A build with `OURA_LAB_API_BASE_URL`, `OURA_LAB_COGNITO_DOMAIN`, and `OURA_LAB_COGNITO_CLIENT_ID` signs in with the Cognito hosted UI (authorization code with PKCE `S256`), connects Oura through `POST /v1/oura/connect`, and draws the existing tray from `GET /v1/snapshot/latest` with `If-None-Match` and an encrypted offline cache. Tokens and the cache are encrypted with an Android Keystore key. Without those settings the app runs on fixtures and the goldens are unchanged. Settings come from Gradle properties, `local.properties`, or the environment and are never committed.
- `.github/workflows/deploy.yml` is enabled for `dev` (step 7f-2). The job uses the GitHub environment, assumes the role from `AWS_DEPLOY_ROLE_ARN` with the account id masked, and passes the environment secrets and variables to the five stack parameters through step `env`.
- Backend handlers in `src/oura_lab/backend/`: `api-read`, `oura-connect`, `me-delete`, and a `sync` job over plain Python ports with in-memory fakes. The user comes only from the verified `sub`. The connect flow uses a one-use `state` and PKCE `S256`. Logs have fixed fields and a test proves no token or health value is logged. Nothing is deployed and nothing imports an AWS client. See `docs/backend.md`.
- boto3 adapters for the backend ports and four Lambda entrypoints in `src/oura_lab/backend/aws/`, tested with stubbed clients and no network.
- `infra/`: a CDK app in Python with the stack for `dev` and `prod`: bucket, table, secret, Cognito user pool, HTTP API with a JWT authorizer, three zip Lambdas and a container image `sync` Lambda, a schedule, alarms, and a budget with a deny action. One role per function, no bare `*` resource. Template tests include planted failures. Nothing is deployed.
- `scripts/check_cloud_literals.py` fails on an account id, an ARN with an account id, a pool id, or a domain in `infra/`, the workflows, and the adapters.
- A CI `infra` job that synthesizes both environments without credentials and builds the sync image, and an inert `deploy.yml` stub that cannot run.
- `run_sync` accepts an optional token store, and `auth` exposes `TokenStorage` and `tokens_from_response`. The default behavior is unchanged.
- The detail prints labels, interval levels, window kickers, titles, and captions from the snapshot, and leaves them out when the keys are absent. Range share uses total. A stale timestamp reads as whole hours. Running total shows the last cumulative value in signed minutes.
- The detail draws the trend tiles when the snapshot carries them: a `3 mo` pill from 60 days, the smoothed hero line, the hold band, nights by zone, a base band, where last night sits, a running total, weekday columns, and a scatter anchor. Column balance is signed minutes.
- Optional detail keys on the v1 snapshot, four synthetic fixtures, and `validate_snapshot`. ADR 0017 records the base band. The forest interval in the contract is 90 percent and the weight slope interval is 80 percent.
- An early tile that already shows the header chip does not draw a second chip inside the chart. On a short line tile, date labels that would sit on the series are dropped.
- A lag tap reads the tapped cell, and the across-lags tile follows that pair. Phone, cover, and portrait open by clipping from the tapped tile. The landscape pane mists. Early tiles above 1x1 use the header chip. A 1x1 cell does not.
- A detail opens with no callout. A tap or drag snaps to a night and draws one dense-glass line in the 32 dp lane. Phone and cover use the ink-bloom and bloom-close timings. The back gesture scales the detail to 0.9 over the scrim. JVM goldens do not show the blur.
- Android line and columns tiles open a detail. The hero detail draws the fixed hold band and nights by zone. The landscape pane follows the selected tile.
- Scatter, stacked, forest, and lag map tiles open a detail on the same skeleton. Range share is not computed on the device. The landscape tray can scroll to blocks past the first three without moving those three.
- A 1x1 columns tile shows the last 7 nights and a large last-night value. Wider columns tiles show 14 nights and keep the value band.
- A 1x1 columns body lays the value, the caption, and the columns in separate rows sized from the tile. A short body drops the caption, then steps the value down a numeral token.
- Android line and columns charts draw inside the brief tiles. The line chart has no base band, because v1 does not carry one.
- Android scatter and stacked charts draw in the tiles the tray already gives them. The scatter trend is anchored at the mean of the displayed points. A stacked null is a gap. A 2x1 stacked tile shows the last 7 present nights. The header does not invent a total.
- Android forest and lag map charts draw in the Associations and Lags tiles. The forest dot is moss. The lag map encodes strength by stone size and sign by shape. p and q are not drawn.
- Android brief shell in `android/`. It reads the synthetic API fixtures, draws the tray from generated tokens, and keeps golden screenshots. It has no network permission. ADR 0016 names Roborazzi.
- v1 data contract in `api/openapi.yaml`, with JSON Schemas for the six chart blocks and synthetic fixtures. No cloud code is added.
- The visual system is in `design/`. Tokens are generated, the pictures are synthetic, and ADR 0015 is the contract.
- Phase 7 is open as a proposal in ADR 0011 through ADR 0014. It stays read only and chart only. The Android shell is the brief tray only.
- Phase 3 pre-registration v1 in ADR 0010. Real-data confirmation runs are blocked until the gate and the held-out unlock.
- `oura-lab coverage` reports row counts, date spans, gaps, and freshness from the local warehouse. `oura-lab context` builds `v_context` from private JSON kept outside the repository. The one-time backfill and the overlap window are described in the runbook. Phase 2 is in progress.
- Gradual cutover runbook in `docs/cutover.md`, and a proposed ADR for legacy scripts, the English brief, and cooldown recording. Nothing in that runbook starts a live run.
- Chart layer: `canvas/brief.tsx` draws each registry class from the brief blocks, and `oura-lab canvas --from <brief.json> --out <file>` stamps a validated brief into that template. The contract is `docs/chart_spec.md`. `stacked` is reserved and is not drawn.
- Brief inference on the same command: forecasts with an in-sample error comparison, lagged Spearman correlations, habit contrasts with Benjamini-Hochberg q-values, an optional configured cycle, an optional weight trend, and candidate ranking with a five-day cooldown. An optional forecast log stays outside the warehouse. The strong-finding clause of the quiet-day rule uses those results.
- Deterministic brief engine: `oura-lab brief --out <brief.json>` reads the local warehouse and writes a brief that passes the validator. Sleep targets load from `OURA_LAB_ANALYTICS_FILE`. A missing file is an error. The command does not call a model or the network, and it does not write the database.
- Statistics helpers in `src/oura_lab/stats.py`: Pearson, Spearman with a seeded permutation p-value, Hedges' g, Benjamini-Hochberg, Theil-Sen, and EWMA. Missing values are dropped and are never treated as zero.
- Brief validator and canvas lint: `oura-lab validate` and `oura-lab lint-canvas`. Extra rules load from `OURA_LAB_RULES_FILE`. A missing file is not an error.
- Sync core for Oura API v2: OAuth2 refresh into a local DuckDB file, chunked pulls, and a process lock.
- Package skeleton for `oura_lab` at version 0.0.0, with uv as the workflow.
- Repository hygiene: ignore rules, a secret-scanning hook, and a privacy guard test.
- Governance docs, architecture decision records, and GitHub templates.
- Continuous integration for lint, types, tests, secret scanning, and pull request checks.
- Short project rules for coding agents, and a cloud agent install command.
