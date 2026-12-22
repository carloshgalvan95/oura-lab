# 0018. Real snapshot producer

- Status: Proposed
- Date: 2026-12-22

## Context

The sync Lambda wrote one committed synthetic snapshot for every user. ADR 0017 noted that no snapshot producer existed in this repository, and `tests/generate_api_fixtures.py` was the only writer of `tests/fixtures/api/`.

The brief engine already computes what the chart blocks need, but it was written for one person. It needs a private analytics file for sleep targets and habit names, and it reads habit tags whose codes can name private categories. The cloud sync has neither a private file nor a per-user rule set, and it does not request `personal_info`.

## Decision

Add `oura_lab.brief.snapshot.build_snapshot`, which turns the synced DuckDB warehouse into a v1 snapshot with the existing engine, and `WarehouseSnapshotBuilder` in `oura_lab.backend`, which runs `validate_snapshot` before it returns. The sync Lambda uses it by default. `FixtureSnapshotBuilder` stays behind `OURA_LAB_SNAPSHOT_BUILDER=fixture`.

The cloud build is neutral by construction:

- Sleep targets are a generic 8 hours, in code, because the private analytics file stays outside this repository and outside the cloud.
- Habit tags are never read. Only the structural exposures in the engine (any nap, late or long nap, steps above the median) reach the forest block, so no tag code, name, or comment can reach a snapshot.
- A block reports its own exact `n` and sets `early` when `n` is below 14. A missing value stays missing. An empty warehouse is an empty snapshot, and a missing table is an error.
- Series carry the latest 90 valid nights and the association tests read the latest 180 days, so the cost of one run is bounded.

The contract is unchanged. The producer fills only keys that `api/` already defines.

## Consequences

- Deployed `dev` and `prod` Lambdas write snapshots from the user's own warehouse. The synthetic fixture is no longer in the image.
- A person's real targets and named habits cannot appear in the cloud snapshot. Showing them would need a per-user, consented settings path, which is a later decision.
- The generic target changes the sleep debt term of the fatigue index for anyone whose real target differs. The index is descriptive, and the block says nothing about cause.
- A long history makes one sync run slower, bounded by the two windows above.

## Alternatives considered

- Reading `OURA_LAB_ANALYTICS_FILE` in the Lambda. That puts a private file in the cloud and has no per-user shape.
- Passing tags through with a deny list of labels. A deny list cannot know every private category, so the safe default is to read none.
- Building the snapshot on the device. The client stays read only and chart only, and the contract says the snapshot is the server's output.
