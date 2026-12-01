# 0002. Evolve the Python and DuckDB pipeline

- Status: Accepted
- Date: 2026-11-30

## Context

The lab's analytical store is DuckDB, used from Python. Ingestion, deterministic analytics, validation, and chart-only briefs are planned as that pipeline, evolved in this public repository one pull request at a time. Phase 0 does not add pipeline code. The open choice is whether to keep that direction or to migrate the store to Postgres before the pipeline lands here.

Database files must stay out of git. The privacy boundary is [ADR 0001](0001-public-repo-and-privacy-boundary.md).

## Decision

I will evolve the existing Python and DuckDB pipeline. I will not migrate to Postgres at this stage.

## Consequences

- Later pull requests add Python modules under `src/oura_lab/` and talk to DuckDB. They extend those modules instead of starting a second stack.
- DuckDB files stay on the machine that runs the pipeline, outside this repository. `OURA_DATA_DIR` names that directory. `*.duckdb` stays gitignored.
- SQL written for this lab targets DuckDB.
- A later ADR can revisit Postgres if a local file stops being enough. Until that ADR, I will not add a Postgres service, a migration, or a second store.
- This decision does not start phase 6 (MCP) or phase 7 (Android).

## Alternatives considered

- Migrate to Postgres now. I rejected this. It adds a service to install and operate before the Python pipeline is in this repository, and it does not change the privacy boundary.
- Keep analytical results only in CSV files. I rejected this. Repeated queries over a growing series are the job DuckDB already covers, and CSV files are easy to commit by mistake.
