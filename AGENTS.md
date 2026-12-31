# Agent guide

This file is the long-form guide for coding agents in this repository. Short rules in `.cursor/rules/` point here. If a rule and this file disagree, this file wins and the rule must be corrected.

## What this repository is

Oura Lab is my public portfolio repository for a personal data science lab on Oura ring data. The work I plan to land here is ingestion from the Oura API v2 with OAuth2 into DuckDB, deterministic analytics (correlations with lags, forecasts, and N-of-1 experiments), a validator, and chart-only daily briefs.

Phase 0 is the repository scaffold and the project rules. The sync core is in the tree: `uv run oura-lab sync` and `uv run oura-lab sync --backfill`. Statistics helpers and the brief validator are in the tree: `uv run oura-lab validate` and `uv run oura-lab lint-canvas`. The deterministic brief engine is in the tree: `uv run oura-lab brief --out <brief.json>`. It reads the local warehouse and `OURA_LAB_ANALYTICS_FILE`, and it includes forecasts, lagged correlations, and habit contrasts. Charts are in the tree: `canvas/brief.tsx`, stamped with `uv run oura-lab canvas --from <brief.json> --out <file>`. The contract is `docs/chart_spec.md`. `uv run oura-lab coverage` reports gaps in the local warehouse. `uv run oura-lab context` builds `v_context` from private JSON outside this repository. There is no `v_daily` view.

## What this repository is not

It is not a medical product. It does not store health data, tokens, calendar data, or personal identifiers. Phase 6 (MCP) must not be started. Phase 7 is open as a proposal in ADR 0011 through ADR 0014. The Android shell draws the line, columns, scatter, stacked, forest, and lag map charts in the brief tray. Every tile opens a detail for its block. A tap reads one night, or the tapped lag cell, into a glass callout. The detail opens from the tile. Early tiles above 1x1 show the header chip. It stays read only and chart only. No health data, hosts, or box paths enter this repository.

## Phases

- Phase 0: Repository scaffold and project rules. Status: in progress.
- Phase 1: Productize the existing pipeline (ingestion, analytics, validator, charts as a clean package with synthetic tests and CI). Status: in progress.
- Phase 2: Coverage, warehouse and one-time historical backfill. Status: in progress.
- Phase 3: Analytics the Oura app does not offer (harden and extend). Status: not started. [ADR 0010](docs/adr/0010-phase-3-preregistration.md) locks v1. Real-data confirmation runs are blocked until the gate and the held-out unlock.
- Phase 4: Forecasts with measured error against observed values. Status: not started.
- Phase 5: N-of-1 experiments, one at a time, preregistered. Status: not started.
- Phase 6: MCP of aggregates and API-driven narrative. Status: do not start.
- Phase 7: Product app, native Android first, then an iPhone PWA, on AWS. Status: open. Proposed in [ADR 0011](docs/adr/0011-phase-7-platform-and-api-contract.md) through [ADR 0014](docs/adr/0014-phase-7-cost-model-and-guardrails.md). The visual contract is [design/](design/README.md) and [ADR 0015](docs/adr/0015-visual-contract-and-design-system.md). The Android shell draws the line, columns, scatter, stacked, forest, and lag map charts in the brief tray. Every tile opens a detail for its block. A tap reads one night, or the tapped lag cell, into a glass callout. The detail opens from the tile. Early tiles above 1x1 show the header chip. Screenshot goldens are [ADR 0016](docs/adr/0016-android-screenshot-tests.md). It stays read only and chart only. No health data, hosts, or box paths enter this repository.

## Layout

- `src/oura_lab/`: importable package. `stats.py` is the statistics helpers. `validate.py` is the brief validator and the canvas lint. `brief/` builds a brief from the warehouse, and `brief/snapshot.py` builds the v1 API snapshot from it. `canvas.py` stamps a brief into the chart template. `coverage.py` reports warehouse gaps. `context.py` builds `v_context`. `backend/` is the cloud backend as plain handlers behind ports, with in-memory fakes. `backend/snapshot_builder.py` is the real snapshot builder for the sync job ([ADR 0018](docs/adr/0018-real-snapshot-producer.md)). `backend/aws/` holds the boto3 adapters and the Lambda entrypoints. `brief/sleep_hub.py` builds the optional `domains.sleep` block for the Android hub ([ADR 0019](docs/adr/0019-personal-hub-factual-metrics.md)). `brief/heart_hub.py` builds the optional `domains.heart` block ([ADR 0022](docs/adr/0022-personal-hub-workouts-heart.md)).
- `canvas/brief.tsx`: the chart template. One DATA line, inline SVG, no tables.
- `tests/`: tests and synthetic fixtures.
- `api/`: the v1 data contract (`openapi.yaml` and JSON Schemas). Clients ignore unknown keys inside v1. Optional detail keys are in the contract and in [ADR 0017](docs/adr/0017-detail-contract-additions.md). The detail draws the trend tiles, labels, interval levels, and range share when a snapshot carries them. An optional `domains.sleep` block carries up to 90 nights of factual sleep metrics and 5 minute hypnograms for the last 28 ([ADR 0019](docs/adr/0019-personal-hub-factual-metrics.md)). It is not a seventh chart block, and old clients ignore it. An optional `domains.night_vitals` block carries up to 90 nights of overnight HRV, lowest night heart rate, breathing and temperature deviation, a personal band from 14 nights, and 5 minute HR and HRV series for the last 14 nights ([ADR 0020](docs/adr/0020-personal-hub-night-vitals.md)). An optional `domains.activity` block carries up to 90 calendar days of steps, calories, an energy-equivalent walking distance and minutes by intensity, and optionally the Oura daily stress summary with stress and recovery minutes, the resilience level, rest mode periods and a 5 minute activity class for the last 14 days ([ADR 0021](docs/adr/0021-personal-hub-activity-stress.md)). The current day is marked `partial`. There is no intraday stress series. It reads only the `daily` scope data already synced. An optional `domains.heart` block carries up to 90 days of awake heart rate range, 28 days of workouts and sessions, and a 5 minute day curve for the latest 14 days ([ADR 0022](docs/adr/0022-personal-hub-workouts-heart.md)).
- `design/`: the visual system. Tokens are generated from `design/tokens/design-tokens.json`. Do not hand-edit `tokens.css` or `OuraLabTokens.kt`. Pictures and numbers there are synthetic only.
- `android/`: the brief shell. One module, fixtures from `tests/fixtures/api/`. The `INTERNET` permission is declared for live mode only. With blank backend settings the app runs on fixtures and opens no connection. With `OURA_LAB_API_BASE_URL`, `OURA_LAB_COGNITO_DOMAIN`, and `OURA_LAB_COGNITO_CLIENT_ID` set at build time it signs in with Cognito (code flow with PKCE), connects Oura, and reads the live API. Those values come from Gradle properties, `local.properties`, or the environment and are never committed. Tokens and the cached snapshot are encrypted with an Android Keystore key and stay out of backups. The six chart blocks draw inside the existing tiles. When the snapshot carries `domains.sleep`, a Sleep tile sits beside Night vitals on Today and follows the 7 day strip, Nights draws the hypnogram of the chosen night, Highlights has a Sleep filter, and Sleep opens its own detail with a scrubbable hypnogram, a stage bar, and a duration trend. When it carries `domains.night_vitals`, Today adds one Night vitals tile (HRV, Night HR and temperature) that follows the same strip, Nights draws overnight HRV and heart rate curves under the hypnogram, Highlights has a Heart & recovery filter with HRV and Night HR cards, each with a chart and a narrative line, and the Night vitals detail has a short metric pill bar and a 1 wk, 1 mo, 3 mo range. When it carries `domains.activity`, Today adds an Activity tile (steps and an intensity bar) and a Stress tile (stress and recovery minutes, with Balance as a sub-metric) in one row after the vitals row, then a Top signal card, Nights shows the day before as a context strip, Highlights has Activity and Stress filters with weekday patterns and rest mode shaded, and each tile opens an Activity or Stress detail. When it carries `domains.heart`, Heart rate and Workouts sit under More metrics, collapsed on the phone, Nights may show the last relaxation session, Highlights has a Workouts filter with labeled type bars and a separate intensity bar, the Heart rate charts use indigo, and the Workouts detail follows the selected range. Every part but the steps is optional, and a card or filter whose part is missing is hidden. Recovery and Balance are the blocks named `fatigue` and `stress_balance`, with no fallback. Every tile opens a detail screen. A tap reads one night, or the tapped lag cell, into a glass callout. The detail opens from the tile. Early tiles above 1x1 show the header chip. The generated Compose tokens are written into the module by `design/tools/build_tokens.py`. Do not hand-edit that copy. The app follows the system light or dark theme (Washi tray and Sumi) with no in-app toggle. Connect Oura first shows a short consent screen. Agreeing calls `POST /v1/me/consent` with the bundled consent text version, which a test keeps equal to the deployment default. Only then does Connect Oura open Oura's page in the default browser, and the `ouralab://oauth/oura` link returns to the app. The launcher icon is the adaptive set from `design/icons/android`, and a test keeps the app copy identical.
- `infra/`: the CDK app in Python. It declares the AWS resources, the IAM roles, and the `sync` image build. It is synthesized and tested as a template. The `dev` stack (synthetic data) and the `prod` stack are deployed through the manual GitHub Actions deploy workflow with OIDC, and the Android app can run against the live read-only API. Synth needs no credential, and no account id, ARN, pool id, or domain is written here. `scripts/check_cloud_literals.py` enforces that. See `docs/backend.md`.
- `docs/`: definition of done, privacy, the chart spec, the runbook, the backend handlers, and the release guide.
- `docs/adr/`: architecture decision records.
- `.github/`: templates, code owners, and workflows. `deploy.yml` is manual only and enabled for `dev` and `prod`. The required reviewers of the `prod` GitHub environment gate production deployments. `release.yml` runs on a `v*` tag, builds the signed release APK from the `release` GitHub environment, and attaches it to a GitHub Release ([docs/release.md](docs/release.md)).
- `scripts/`: small repository checks, including the cloud literal check.
- `.cursor/rules/`: short rules that point at this file.
- `.cursor/environment.json`: cloud agent install command.

## Identity

Before the first commit, set:

```
git config user.name "Carlos Galván"
git config user.email "carloshgalvan95@gmail.com"
```

Author and committer must both be that name and address. Check with:

```
git log -1 --format='%an %ae %cn %ce'
```

## Git and pull requests

I open and update pull requests myself. A coding agent pushes only the branch named in its task and does not open or update a pull request. Do not push to `main`.

Branch prefixes: `feat/`, `fix/`, `docs/`, `chore/`, `ci/`, `test/`, `refactor/`, `perf/`, `build/`.

Commit messages follow Conventional Commits, in English, one logical change each. No trailers. No `Co-authored-by` line. No tool or product name in the message.

Before pushing, run:

```
uv sync --locked
make check
```

Then confirm the author and committer line above, and confirm commit messages on the branch have no co-author trailer:

```
git log origin/main..HEAD --format=%B | grep -ci co-authored
```

That count must be 0. Keep the pull request medium sized, with atomic commits.

Before pushing, compare this file, `README.md`, and `.cursor/rules/` with the diff. If the pull request changes a command, the layout, behavior, the privacy boundary, or a phase status, those files must describe the new state. If none of them described what changed, say that in the report.

## Forbidden content

Do not add health data, tokens, calendar data, personal identifiers, or host paths. Do not add a secret, a filled `.env` file, a database file, or an operational brief or agenda export.

Tests and examples use synthetic data only. Sensitive labels never appear in text, logs, tests, or commits. Sensitive labels include condition names, medication names, doses, and other personal categories. Do not invent examples of them.

Do not print or log secrets.

A model sees only precomputed aggregates. It does not see a raw personal series.

Do not use a typographic long dash (U+2014 or U+2013). Use a hyphen, a comma, or a new sentence.

Do not write a host path. The private data directory is configured with `OURA_DATA_DIR` and stays outside this repository. Sensitive labels and extra validator phrases load from `OURA_LAB_RULES_FILE`, which also stays outside this repository. Without that file the validator uses the neutral patterns and an empty sensitive-label list.

## Python

Type public functions. Ruff formats and lints at line length 100. Mypy runs in strict mode on `src`.

If a required column is missing or empty, raise an error. A missing value is never zero.

Extend an existing module. Do not create a parallel module for the same job.

Keep diffs small. Do not reformat unrelated lines. Do not add an abstraction that the task did not ask for.

## Tests

A test must fail when the behavior it guards is wrong. Use synthetic data with a known outcome for any statistic. Do not write a test whose only assertion is that a document contains a phrase. Fix the random seed when a test uses randomness.

The repository hygiene checks are different: they fail when a tracked file breaks a privacy rule. That is a real defect, so those tests stay.

## Analytics and claims

Use observational language: "is associated with", "coincided". Do not claim a cause.

Every finding reports n. When n is below 14, flag the finding as an early signal.

Do not give medical advice or suggest a dose.

Preregister a measurement before running it. The preregistration names the reference, the candidates, the numeric acceptance rule, and the data. Thresholds do not move afterwards. A holdout is evaluated once. Phase 3 v1 is [ADR 0010](docs/adr/0010-phase-3-preregistration.md). Real-data confirmation runs are blocked until the gate and the held-out unlock.

N=1 is not proof of causality.

## Docs and ADRs

Write docs in English. An ADR uses Context, Decision, and Consequences. Add an ADR when a choice is hard to reverse or sets a boundary for later work. Keep the README, this file, and the runbook in sync with behavior.

A pull request that changes a command, the layout, behavior, the privacy boundary, or a phase status also updates `README.md`, this file, and every file under `.cursor/rules/` that describes the change.

## Workflow

Read the task fully. Read the real source of truth before editing. Stay inside the task. Report an out-of-scope finding instead of fixing it.

Run `make check` before pushing. In the report, include commit hashes and subjects, the check output, the files touched, what changed in `README.md`, this file, and `.cursor/rules/`, and any deviation. If those files needed no edit, say why.

## Changing the rules

Keep each rule shorter than this file, and keep it consistent with this file. A pull request that changes something a rule describes updates that rule in the same pull request. A change that only edits the rules still comes from a `docs/` branch.
