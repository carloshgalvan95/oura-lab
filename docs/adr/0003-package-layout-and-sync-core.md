# 0003. Package layout and sync core

- Status: Accepted
- Date: 2026-11-30

## Context

Phase 1 productizes ingestion. The Oura API v2 is described by the OpenAPI document `openapi-1.43.json` (OpenAPI 3.1.0, info.version 2.0) published at `https://cloud.ouraring.com/v2/static/json/openapi-1.43.json`. Paths, query parameters, and field names in the sync core come from that document.

[ADR 0002](0002-evolve-python-duckdb-pipeline.md) already chose Python and DuckDB. The open choice for this step is how the sync is packaged, which HTTP client it uses, and how personal info is treated. The documented rate limit is 5000 requests per 5 minutes. Date windows keep a sync well under that limit.

Oura refresh tokens are single use. A refresh that is not stored before the new access token is used can lock the owner out of further refreshes.

## Decision

The sync core lives in `src/oura_lab/` as small single-purpose modules: `config`, `auth`, `http`, `endpoints`, `storage`, `sync`, `lock`, and `cli`. HTTP uses the standard library `urllib`. The store is one DuckDB file, `oura.duckdb`, in the directory named by `OURA_DATA_DIR`.

Schemas use the property names from OpenAPI document 1.43. Nested objects and arrays are stored as JSON text under those names. Every row also has `raw` and `synced_at`. `personal_info` is off unless `OURA_INCLUDE_PERSONAL_INFO` is set, because that document contains personal identifiers.

## Consequences

- Tests inject the transport and the sleep function. They do not use the network and they do not sleep.
- A later phase that adds analytics reads these tables. This ADR does not add a `v_daily` view, a scheduler, or a second store.
- The new token pair is stored before the new access token is used. A 401 whose body reports a missing scope or says "not authorized access" does not refresh.
- An incremental sync covers today plus the previous N days (`OURA_OVERLAP_DAYS`, default 3), so the default window is 4 calendar days.
- A missing field stays NULL. The original record is kept in `raw`.
- Chunks are at most 90 days for date collections and 30 days for datetime collections. `end_date` is exclusive. Datetime windows use the same exclusive boundary because the OpenAPI document does not say whether `end_datetime` is inclusive.

## Alternatives considered

- A third-party HTTP library. I rejected this. `urllib` is enough, and the only new dependency is DuckDB.
- Postgres. Already rejected in ADR 0002.
- Requesting `personal_info` by default. I rejected this. The response includes personal identifiers, and pulling them should be an explicit choice.
