# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- An incremental sync covers today plus the previous N days. The default of 3 is 4 calendar days.
- A 401 whose body mentions a scope does not refresh the single-use token.
- The project docs now say the sync core, the statistics helpers, the brief validator, and the deterministic brief engine are present. Charts, forecasts, and habit inference are still not implemented.
- A pull request that changes a command, the layout, behavior, the privacy boundary, or a phase status also updates README.md, AGENTS.md, and the rule that describes it.

### Added

- Deterministic brief engine: `oura-lab brief --out <brief.json>` reads the local warehouse and writes a brief that passes the validator. Sleep targets load from `OURA_LAB_ANALYTICS_FILE`. A missing file is an error. The command does not call a model or the network, and it does not write the database.
- Statistics helpers in `src/oura_lab/stats.py`: Pearson, Spearman with a seeded permutation p-value, Hedges' g, Benjamini-Hochberg, Theil-Sen, and EWMA. Missing values are dropped and are never treated as zero.
- Brief validator and canvas lint: `oura-lab validate` and `oura-lab lint-canvas`. Extra rules load from `OURA_LAB_RULES_FILE`. A missing file is not an error.
- Sync core for Oura API v2: OAuth2 refresh into a local DuckDB file, chunked pulls, and a process lock.
- Package skeleton for `oura_lab` at version 0.0.0, with uv as the workflow.
- Repository hygiene: ignore rules, a secret-scanning hook, and a privacy guard test.
- Governance docs, architecture decision records, and GitHub templates.
- Continuous integration for lint, types, tests, secret scanning, and pull request checks.
- Short project rules for coding agents, and a cloud agent install command.
