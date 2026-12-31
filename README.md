# Oura Lab

Oura Lab is my public portfolio repository for a personal data science lab on Oura ring data.

The lab covers four kinds of work:

- Ingestion from the Oura API v2, with OAuth2, into DuckDB.
- Deterministic analytics: correlations with lags, forecasts, and N-of-1 experiments.
- A validator for those results.
- Chart-only daily briefs.

Phase 0 is the repository scaffold and the project rules. The sync core is in the tree: `uv run oura-lab sync` and `uv run oura-lab sync --backfill`. Statistics helpers and the brief validator are in the tree: `uv run oura-lab validate` and `uv run oura-lab lint-canvas`. The deterministic brief engine is in the tree: `uv run oura-lab brief --out <brief.json>`. It includes forecasts, lagged correlations, and habit contrasts. Charts are in the tree: `canvas/brief.tsx`, stamped with `uv run oura-lab canvas --from <brief.json> --out <file>`. The chart contract is [docs/chart_spec.md](docs/chart_spec.md). `uv run oura-lab coverage` reports warehouse gaps. `uv run oura-lab context` builds `v_context` from private JSON kept outside this repository. The schemas are in [docs/context.md](docs/context.md).

## What this repository is not

This repository is not a medical product, and it does not give medical advice. It is not a place to store health data, tokens, calendar data, or personal identifiers. Phase 6 (MCP) must not be started. Phase 7 is open as a proposal in ADR 0011 through ADR 0014. It stays read only and chart only. No health data, hosts, or box paths enter this repository.

## No health data

This repository is public. I keep health data, tokens, calendar data, personal identifiers, and host paths out of it. Tests and examples use synthetic data only. The privacy boundary is described in [docs/privacy.md](docs/privacy.md) and in [ADR 0001](docs/adr/0001-public-repo-and-privacy-boundary.md).

## Quickstart

I use [uv](https://docs.astral.sh/uv/) as the standard workflow. Python is pinned to 3.13.

Install uv from the uv documentation, then:

```bash
uv sync --locked
make check
```

`uv sync --locked` creates a virtual environment from `uv.lock`. `make check` runs Ruff, the format check, mypy, and pytest with coverage.

An incremental sync covers today plus the previous N days. N comes from `OURA_OVERLAP_DAYS` and defaults to 3, so the window is 4 calendar days. The command and the backfill are described in [docs/runbook.md](docs/runbook.md).

`uv run oura-lab validate <brief.json>` checks a brief against the product rules. `uv run oura-lab lint-canvas <file>` checks a canvas file. Both are read-only. The brief contract, the exit codes, and `OURA_LAB_RULES_FILE` are in the runbook. `src/oura_lab/stats.py` holds the small statistics used by later analytics. It is pure Python and drops missing values instead of treating them as zero.

`uv run oura-lab brief --out <brief.json>` builds that brief from the local warehouse. It does not call a model or the network, and it does not write the database. Sleep targets, habit names, and optional log paths come from `OURA_LAB_ANALYTICS_FILE`, which stays outside this repository. The command, the exit codes, and the method are in the runbook.

`uv run oura-lab canvas --from <brief.json> --out <file>` copies `canvas/brief.tsx` and replaces its DATA line with the brief. It writes the file only when the brief passes `validate` and the result passes `lint-canvas`. The template path defaults to `canvas/brief.tsx`.

Other targets are `make lint`, `make format`, `make typecheck`, `make test`, and `make install`. `make secrets` runs gitleaks when the binary is installed. I run that scan myself. See [docs/runbook.md](docs/runbook.md).

## Repository layout

```
.
|-- AGENTS.md
|-- CHANGELOG.md
|-- CONTRIBUTING.md
|-- LICENSE
|-- Makefile
|-- README.md
|-- SECURITY.md
|-- .cursor/
|   |-- environment.json
|   `-- rules/
|-- .editorconfig
|-- .env.example
|-- .gitattributes
|-- .github/
|   |-- CODEOWNERS
|   |-- ISSUE_TEMPLATE/
|   |-- PULL_REQUEST_TEMPLATE.md
|   |-- dependabot.yml
|   `-- workflows/
|-- .gitignore
|-- .pre-commit-config.yaml
|-- android/
|-- api/
|-- canvas/
|   `-- brief.tsx
|-- design/
|-- docs/
|   |-- adr/
|   |-- backend.md
|   |-- chart_spec.md
|   |-- definition_of_done.md
|   |-- privacy.md
|   `-- runbook.md
|-- infra/
|-- pyproject.toml
|-- scripts/
|-- src/oura_lab/
|-- tests/
|   `-- fixtures/
`-- uv.lock
```

`src/oura_lab/` is the importable package. `src/oura_lab/brief/` is the deterministic brief engine. `src/oura_lab/backend/` is the cloud backend as handlers behind ports, with in-memory fakes. Its sync job builds the chart snapshot from the user's own warehouse (ADR 0018). `src/oura_lab/backend/aws/` holds the boto3 adapters and the Lambda entrypoints. `infra/` is the CDK app that declares the AWS resources. The stack is synthesized and tested as a template. The `dev` stack (synthetic data) and the `prod` stack are deployed through the manual GitHub Actions deploy workflow with OIDC, and the Android app can run against the live read-only API. See [docs/backend.md](docs/backend.md). `canvas/brief.tsx` is the chart template. `tests/fixtures/` holds synthetic data only. `design/` is the visual system. Its tokens are generated, and its pictures use synthetic data only. `android/` is the brief shell: one screen, the six chart blocks in the existing tiles. By default it reads bundled fixtures and opens no connection. A build with backend settings signs in with Cognito and reads the live read-only API. It follows the system light or dark theme with no in-app toggle. Connect Oura first shows a short consent screen that records consent through `POST /v1/me/consent`, then opens Oura's page in the default browser. The launcher icon is adaptive, with a monochrome layer for themed icons. See [android/README.md](android/README.md). `api/` is the v1 data contract, described in [docs/api.md](docs/api.md). Optional detail keys are in that contract and in [ADR 0017](docs/adr/0017-detail-contract-additions.md). The detail draws the trend tiles, labels, interval levels, and range share when a snapshot carries them. A snapshot can also carry an optional `domains.sleep` block of factual Oura sleep metrics (ADR 0019). It adds a Sleep tile beside Night vitals on Today, a 5 minute hypnogram on Nights, a Sleep finding in Highlights, and a Sleep detail. An optional `domains.night_vitals` block adds the overnight HRV, the lowest night heart rate, breathing and temperature deviation (ADR 0020): one Night vitals tile on Today, overnight curves under the hypnogram on Nights, a Heart & recovery filter in Highlights, and a Night vitals detail. An optional `domains.activity` block adds the day (ADR 0021): steps, calories, an energy-equivalent distance and minutes by intensity, with Oura's daily stress summary, resilience level and rest mode periods when they are present. It gives Activity and Stress tiles on Today, with Balance as a sub-metric of Stress, a short context strip of the day before on Nights, Activity and Stress filters in Highlights with weekday patterns, and an Activity detail and a Stress detail. An optional `domains.heart` block adds awake heart rate, workouts and sessions (ADR 0022): Heart rate and Workouts under More metrics on Today, a last relaxation session on Nights, a Workouts filter in Highlights, and Heart rate and Workouts details. Oura's own scores stay out of the main view. `docs/adr/` holds architecture decision records. `AGENTS.md` is the long-form guide for coding agents. Short project rules live under `.cursor/rules/` and point at that guide.

A pull request that changes a command, the layout, behavior, the privacy boundary, or a phase status also updates this file, `AGENTS.md`, and the rule that describes the change.

## Roadmap

- Phase 0: Repository scaffold and project rules. Status: in progress.
- Phase 1: Productize the existing pipeline (ingestion, analytics, validator, charts as a clean package with synthetic tests and CI). Status: in progress.
- Phase 2: Coverage, warehouse and one-time historical backfill. Status: in progress.
- Phase 3: Analytics the Oura app does not offer (harden and extend). Status: not started. [ADR 0010](docs/adr/0010-phase-3-preregistration.md) locks v1. Real-data confirmation runs are blocked until the gate and the held-out unlock.
- Phase 4: Forecasts with measured error against observed values. Status: not started.
- Phase 5: N-of-1 experiments, one at a time, preregistered. Status: not started.
- Phase 6: MCP of aggregates and API-driven narrative. Status: do not start.
- Phase 7: Product app, native Android first, then an iPhone PWA, on AWS. Status: open. Proposed in [ADR 0011](docs/adr/0011-phase-7-platform-and-api-contract.md) through [ADR 0014](docs/adr/0014-phase-7-cost-model-and-guardrails.md). The visual contract is [design/](design/README.md) and [ADR 0015](docs/adr/0015-visual-contract-and-design-system.md). The Android shell draws the line, columns, scatter, stacked, forest, and lag map charts in the brief tray. Every tile opens a detail for its block. A tap reads one night, or the tapped lag cell, into a glass callout. The detail opens from the tile. Early tiles above 1x1 show the header chip. A build with backend settings signs in with Cognito (code flow with PKCE), connects Oura through the API, and draws the same tray from the live snapshot. A build without them keeps the fixtures. Screenshot goldens are [ADR 0016](docs/adr/0016-android-screenshot-tests.md). It stays read only and chart only. No health data, hosts, or box paths enter this repository.

## Docs

- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Changelog](CHANGELOG.md)
- [Definition of done](docs/definition_of_done.md)
- [Privacy](docs/privacy.md)
- [Runbook](docs/runbook.md)
- [Release](docs/release.md)
- [Cutover](docs/cutover.md)
- [Chart spec](docs/chart_spec.md)
- [Context view](docs/context.md)
- [API contract](docs/api.md)
- [Architecture decision records](docs/adr/README.md)
- [Agent guide](AGENTS.md)

## License

MIT. See [LICENSE](LICENSE).
