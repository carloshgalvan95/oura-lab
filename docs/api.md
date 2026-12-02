# API contract

Version 1 of the client API is `api/openapi.yaml`. The JSON Schemas are in `api/schemas/`. A client is read-only. It draws charts from a snapshot and does not compute them.

The caller is the subject of the bearer token. No path and no body names a user.

## Versioning

The path starts with `/v1`. Each payload carries `schema_version` with the value `1`. Inside v1, changes are additive. A client ignores keys it does not know. A new chart type needs a new major version, because the six block types are a closed list: `scatter`, `line`, `heatmap`, `bars`, `stacked`, and `columns`. There is no table block.

## What the device may keep

Only the latest snapshot and the app session. Android keeps the snapshot in app-private storage and the session token in secure storage, with no cloud backup. The PWA caches the snapshot and nothing else. Sign-out and disconnect clear that cache. The device never stores an Oura token or the Oura client secret.

## Fixtures

`tests/fixtures/api/` holds synthetic payloads from `tests/generate_api_fixtures.py`, seed 20261201. They are not a personal series.
