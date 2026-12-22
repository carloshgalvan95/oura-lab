# Backend handlers

This describes the code in `src/oura_lab/backend/`. It is the cloud backend of [ADR 0012](adr/0012-phase-7-aws-backend.md) as plain Python behind ports. **Nothing is deployed.** No module imports an AWS client, no test touches the network, and no credential is read. The AWS adapters and the stack are a later step, and creating anything in AWS needs my explicit approval.

The ADRs are still Proposed. If a decision changes, for example the token store, only the adapter behind one port changes.

## Modules

| Module | Job |
| --- | --- |
| `identity.py` | The only place a caller is identified: the verified `sub` claim. |
| `keys.py` | Object keys, table keys, and secret names, all built from a `Sub`. |
| `ports.py` | The interfaces: `SnapshotStore`, `UserTable`, `TokenVault`, `AppCredentials`, `OuraOAuth`, `AccountDirectory`, `SnapshotBuilder`, `Clock`, `RandomSource`. |
| `memory.py` | In-memory implementations and a fake Oura authorization server, for tests. |
| `system.py` | The real clock and the secure random source. |
| `responses.py` | HTTP API response shapes and the shared request wrapper. |
| `logs.py` | The structured log line and the user reference. |
| `consent.py` | The consent rule shared by the handlers and the sync job. |
| `settings.py` | Settings read from environment variables. |
| `oura_oauth.py` | The authorize URL, PKCE `S256`, and the code exchange over `oura_lab.http`. |
| `api_read.py` | Lambda `api-read`. |
| `oura_connect.py` | Lambda `oura-connect`. |
| `me_delete.py` | Lambda `me-delete`. |
| `sync_job.py` | Lambda `sync`. |

A handler is a plain function `handler(event, deps)` over an API Gateway HTTP API payload format 2.0 dictionary. `deps` is a frozen dataclass of ports and settings, so each Lambda declares exactly what it may touch.

## Routes

Bodies are checked against `api/schemas/` in the tests and carry `schema_version` `"1"`. The seven client routes are the paths in `api/openapi.yaml`.

| Route | Lambda | Success | Errors |
| --- | --- | --- | --- |
| `GET /v1/snapshot/latest` | api-read | 200, `snapshot` | 401, 403 `no_consent`, 404 `not_found` |
| `GET /v1/status` | api-read | 200, `status` | 401 |
| `GET /v1/me/consent` | api-read | 200, `consent` | 401 |
| `GET /v1/blocks/{id}` | api-read | 200, `chart-block` plus `schema_version` | 401, 403, 404 |
| `POST /v1/oura/connect` | oura-connect | 200, `connect` | 401, 403 |
| `POST /v1/me/disconnect` | me-delete | 200, `ack` | 401 |
| `DELETE /v1/me/data` | me-delete | 200, `ack` | 401 |
| `GET /oauth/oura/callback` | oura-connect | 302 to the app return URI | 400 |

`GET /oauth/oura/callback` is a browser redirect from Oura, not a client call, so it is not in `api/openapi.yaml`. It has no authorizer. An unknown route is a 404 `not_found`. An unexpected failure is a generic 500 and the log holds only the exception class name.

## Identity

`identity.sub_from_event` reads `requestContext.authorizer.jwt.claims.sub`. A missing, empty, or malformed value is a 401 with `{"schema_version": "1", "error": "unauthorized"}`. The accepted shape is 1 to 128 ASCII letters, digits, and hyphens. Nothing else in the event names a user: a `sub` or `user_id` in the path, the query string, or the body is never read, and tests plant them to prove it.

Key builders take a `Sub`, so a raw string cannot become a key. A prefix is `users/{sub}/` with the trailing slash, so one user's prefix never matches another's.

The callback has no token. It learns the user from the stored `state` only.

## Consent

Consent is current when the stored record's `text_version` equals the version configured for the deployment. There is no consent write endpoint in the contract, so no handler writes consent. Tests seed records through the fake table. How the app records consent is decided before the Android network step.

`GET /v1/me/consent` returns the current text version always. `scopes` is the stored list when consent is current, otherwise empty.

## Status

A user the table does not know is `needs_reauth` false, `sync_state` `idle`, `stale` false. `needs_reauth` is also true for a disconnected user, because that user must reconnect.

## Connect flow

1. `POST /v1/oura/connect` needs current consent. It draws a random `state` and a PKCE verifier, stores both bound to the caller with a TTL, and returns the Oura authorize URL built from configuration, with `code_challenge_method=S256`.
2. Oura redirects the browser to the callback. The handler consumes the `state` (one use, even when expired), so a reused, expired, unknown, or malformed `state` is a bare 400 and Oura is not called.
3. With a valid `state` the handler checks consent is still current, exchanges the code with the client secret, writes the pair to the `TokenVault`, marks the user connected, and redirects to the app return URI with `status=ok`. Denial, a missing code, a rejected exchange, or lost consent redirect with `status=error`. The redirect never carries a token.

## Disconnect and delete

Disconnect marks the profile disconnected so sync skips it, asks Oura to revoke the pair through `OuraOAuth.revoke`, and deletes the pair. `revoke` is a no-op until an Oura revoke endpoint is verified ([ADR 0013](adr/0013-phase-7-privacy-boundary-and-multi-user.md)).

Delete does the same, then deletes every object and version under the user prefix, every table item of the user, and the account, in that order. Every step is idempotent and the account goes last, so a failure part way leaves a caller who can sign in and repeat the request. The token port deletes with no recovery window. The AWS call that implements that is chosen after the AWS documentation is checked, when the adapter is written.

## Sync job

The input is `{"sub": "<user>"}` from the scheduler, checked with the same shape rule. The job takes a lease with an owner and a TTL, and a busy lease is a clean exit with status `lease_busy`. The lease is released in `finally`, and only by its owner.

It skips a user the table does not know, a disconnected user, a user without current consent, and a user who needs to reauthorize. Otherwise it downloads the warehouse to a temporary directory, runs `oura_lab.sync.run_sync` with the vault as the token store, uploads the warehouse, writes the snapshot from the `SnapshotBuilder`, and records the outcome.

`run_sync` takes an optional token store. `TokenRefresher` saves a refreshed pair to that store before it returns the new access token, so the vault holds the new pair before any request uses it. An `AuthError`, which includes a spent refresh token, marks the user `needs_reauth` and stops. Any other failure marks the user in error, releases the lease, and re-raises so the invocation counts as an error.

The only `SnapshotBuilder` is `FixtureSnapshotBuilder`, which returns a committed synthetic fixture. Mapping the brief engine output to a snapshot is a later step.

## Logging

One JSON line per request or run, with these fields only: `event`, `route`, `status`, `duration_ms`, `request_id`, `user`, `error`. `route` is the route template, never a path. `status` is an HTTP status for a request and an outcome word for a run. `user` is the first 12 hex characters of SHA-256 over a configured salt and the `sub`, never the `sub`. `error` is an exception class name, never its message.

Nothing else is logged by the backend: no token, header, authorization code, verifier, `state`, secret, snapshot body, or health value. A test feeds synthetic values for each of those through every handler and the sync job, and fails when one appears in a log line or in the framework logs.

## Configuration

`settings.load_backend_settings` reads these variables. There are no defaults for private values.

| Variable | Meaning |
| --- | --- |
| `OURA_LAB_ENV_PREFIX` | Lowercase path prefix for secret names, for example the environment name. |
| `OURA_LAB_CONSENT_VERSION` | The consent text version now in force. |
| `OURA_LAB_LOG_SALT` | Salt for the user reference. |
| `OURA_LAB_APP_RETURN_URI` | Where the callback sends the app. A custom scheme, no query. |
| `OURA_LAB_OURA_REDIRECT_URI` | The callback URL registered with Oura. |
| `OURA_LAB_OURA_SCOPES` | Space-separated Oura scopes to request. |
| `OURA_LAB_STATE_TTL_SECONDS` | Optional. Default 600. |
| `OURA_LAB_LEASE_TTL_SECONDS` | Optional. Default 360. |

Real values live in private deployment configuration. The tests use placeholders.

## Known limits

- A delete does not wait for a running sync. A sync that holds the lease can upload a warehouse after the delete. Closing that gap needs the delete to take the lease or a tombstone, which is a decision for the adapter step.
- Pending OAuth `state` items are keyed by the state value, so deleting a user's items does not remove them. The callback re-checks consent, so a flow started before a delete stores nothing.
- `days` on `GET /v1/blocks/{id}` is accepted and ignored. The stored block is returned unchanged.
- A backfill too long for one run is not handled.

## Next steps

The AWS adapters, the CDK stack, and a deploy workflow stub are the next pull request. Enabling any deploy is a separate step after my approval.
