# Oura Lab

Oura Lab is my public portfolio repository for a personal data science lab on Oura ring data.

The lab covers four kinds of work:

- Ingestion from the Oura API v2, with OAuth2, into DuckDB.
- Deterministic analytics: correlations with lags, forecasts, and N-of-1 experiments.
- A validator for those results.
- Chart-only daily briefs.

Phase 0 is this skeleton. Later phases add the pipeline in separate pull requests. There is no pipeline code in the tree yet.

## What this repository is not

This repository is not a medical product, and it does not give medical advice. It is not a place to store health data, tokens, calendar data, or personal identifiers. It is not an MCP server, and it is not an Android app. Those two efforts are phases 6 and 7, and I am not starting them.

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
|-- docs/
|   |-- adr/
|   |-- definition_of_done.md
|   |-- privacy.md
|   `-- runbook.md
|-- pyproject.toml
|-- scripts/
|-- src/oura_lab/
|-- tests/
|   `-- fixtures/
`-- uv.lock
```

`src/oura_lab/` is the importable package. `tests/fixtures/` holds synthetic data only. `docs/adr/` holds architecture decision records. `AGENTS.md` is the long-form guide for coding agents. Short project rules live under `.cursor/rules/` and point at that guide.

## Roadmap

- Phase 0: Repository skeleton (packaging, hygiene, docs, and CI). Status: in progress.
- Phase 1: Ingestion from the Oura API v2 with OAuth2 into DuckDB. Status: not started.
- Phase 2: Deterministic analytics (correlations with lags, and forecasts). Status: not started.
- Phase 3: N-of-1 experiments. Status: not started.
- Phase 4: Validator. Status: not started.
- Phase 5: Chart-only daily briefs. Status: not started.
- Phase 6: MCP. Status: do not start.
- Phase 7: Android. Status: do not start.

Phases 1 to 5 follow the components of the lab, in the order I will build them. Phases 6 and 7 stay closed.

## Docs

- [Contributing](CONTRIBUTING.md)
- [Security](SECURITY.md)
- [Changelog](CHANGELOG.md)
- [Definition of done](docs/definition_of_done.md)
- [Privacy](docs/privacy.md)
- [Runbook](docs/runbook.md)
- [Architecture decision records](docs/adr/README.md)
- [Agent guide](AGENTS.md)

## License

MIT. See [LICENSE](LICENSE).
