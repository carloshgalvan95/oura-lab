# Backend handlers

This describes the code in `src/oura_lab/backend/` and the stack in `infra/`. The handlers are the cloud backend of [ADR 0012](adr/0012-phase-7-aws-backend.md) as plain Python behind ports. `src/oura_lab/backend/aws/` holds the boto3 adapters and the Lambda entrypoints, and `infra/` holds the CDK app that declares the resources. The `dev` stack (synthetic data) and the `prod` stack are deployed through the manual GitHub Actions deploy workflow with OIDC, and the Android app can run against the live read-only API. No test touches the network, no credential is read, and synthesizing the stack needs no AWS account. Deploying is done only by that workflow, and a change to what exists in AWS needs my explicit approval. No host, endpoint, account id, or resource name is written in this repository.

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
| `oura_connect.py` | Lambda `oura-connect`: consent write, connect start, and the Oura callback. |
| `me_delete.py` | Lambda `me-delete`. |
| `sync_job.py` | Lambda `sync`. |
| `snapshot_builder.py` | `WarehouseSnapshotBuilder`, the real `SnapshotBuilder`. It imports DuckDB, so only the sync image uses it. |
| `aws/` | boto3 adapters for the ports and the four Lambda entrypoints. See [AWS adapters](#aws-adapters). |

A handler is a plain function `handler(event, deps)` over an API Gateway HTTP API payload format 2.0 dictionary. `deps` is a frozen dataclass of ports and settings, so each Lambda declares exactly what it may touch.

## Routes

Bodies are checked against `api/schemas/` in the tests and carry `schema_version` `"1"`. The eight client routes are the paths in `api/openapi.yaml`.

| Route | Lambda | Success | Errors |
| --- | --- | --- | --- |
| `GET /v1/snapshot/latest` | api-read | 200, `snapshot` | 401, 403 `no_consent`, 404 `not_found` |
| `GET /v1/status` | api-read | 200, `status` | 401 |
| `GET /v1/me/consent` | api-read | 200, `consent` | 401 |
| `GET /v1/blocks/{id}` | api-read | 200, `chart-block` plus `schema_version` | 401, 403, 404 |
| `POST /v1/me/consent` | oura-connect | 200, `consent` | 400 `invalid_request`, 401, 409 `consent_version_mismatch` |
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

Consent is current when the stored record's `text_version` equals the version configured for the deployment. `POST /v1/me/consent` records it. The body is a JSON object with one field, `text_version`, the version of the text the client showed. The handler stores a record for the version configured for the deployment (`OURA_LAB_CONSENT_VERSION`) and the scopes configured for it (`OURA_LAB_OURA_SCOPES`), stamped with the injected clock. Nothing else in the body is read, so a caller cannot choose scopes or a user. A body that is not a JSON object with a non-empty `text_version` string is a 400 `invalid_request`. A version other than the one in force is a 409 `consent_version_mismatch` and stores nothing. The request is idempotent: when the stored record already has the current version and the configured scopes, nothing is written, the first `accepted_at` stays, and the response is the same. A record with an older version or different scopes is replaced. The route lives in `oura-connect`, which already writes the table, so no role gains a permission. The body and the submitted version are never logged.

`GET /v1/me/consent` returns the current text version always. `scopes` is the stored list when consent is current, otherwise empty.

## Status

A user the table does not know is `needs_reauth` false, `sync_state` `idle`, `stale` false. `needs_reauth` is also true for a disconnected user, because that user must reconnect.

## Connect flow

1. `POST /v1/oura/connect` needs current consent. It draws a random `state` and a PKCE verifier, stores both bound to the caller with a TTL, and returns the Oura authorize URL built from configuration, with `code_challenge_method=S256`.
2. Oura redirects the browser to the callback. The handler consumes the `state` (one use, even when expired), so a reused, expired, unknown, or malformed `state` is a bare 400 and Oura is not called.
3. With a valid `state` the handler checks consent is still current, exchanges the code with the client secret, writes the pair to the `TokenVault`, marks the user connected, and redirects to the app return URI with `status=ok`. Denial, a missing code, a rejected exchange, or lost consent redirect with `status=error`. The redirect never carries a token.

## Disconnect and delete

Disconnect marks the profile disconnected so sync skips it, asks Oura to revoke the pair through `OuraOAuth.revoke`, and deletes the pair. `revoke` is a no-op until an Oura revoke endpoint is verified ([ADR 0013](adr/0013-phase-7-privacy-boundary-and-multi-user.md)).

Delete does the same, then deletes every object and version under the user prefix, every table item of the user, and the account, in that order. Every step is idempotent and the account goes last, so a failure part way leaves a caller who can sign in and repeat the request. The token port deletes with no recovery window. The adapter deletes with `ForceDeleteWithoutRecovery`.

## Sync job

The input is `{"sub": "<user>"}` from the scheduler, checked with the same shape rule. It may also carry `"mode"`: `"incremental"` or `"backfill"`. A missing or `null` mode is automatic. Any other value, including a non-string, returns `invalid_input` before the lease is taken. The job takes a lease with an owner and a TTL, and a busy lease is a clean exit with status `lease_busy`. The lease is released in `finally`, and only by its owner.

It skips a user the table does not know, a disconnected user, a user without current consent, and a user who needs to reauthorize. Otherwise it downloads the warehouse to a temporary directory, runs `oura_lab.sync.run_sync` with the vault as the token store (an explicit `mode` is passed as given; in automatic mode a user with no stored warehouse gets one initial `backfill` and every later run is `incremental`), uploads the warehouse, writes the snapshot from the `SnapshotBuilder`, and records the outcome. The cloud sync requests `personal_info` and stores only `weight`. Newly granted collections (`heartrate`, `workout`, `session`, and the later SpO2, heart health, tag and ring collections) stay inside a 90 day window, chunked, so one run stays under the 5 minute timeout. A 401, 403 or 404 on a declined scope skips that collection and the rest of the sync continues.

## Rollout of consent v2 and the new scopes

The default scopes live in `infra/oura_lab_backend/config.py`: `daily heartrate workout session tag spo2 heart_health personal ring_configuration`. Consent text version `v2` names those data types. Order:

1. Deploy the backend so the stack serves consent `v2` and the new scopes.
2. Install the APK that shows consent `v2`. An older APK that still posts `v1` gets 409.
3. Open the app, accept the new consent, then tap Reconnect Oura so the token carries the new scopes.
4. Wait for the next sync. Until that reconnect, the previous charts stay on screen.

`run_sync` takes an optional token store. `TokenRefresher` saves a refreshed pair to that store before it returns the new access token, so the vault holds the new pair before any request uses it. An `AuthError`, which includes a spent refresh token, marks the user `needs_reauth` and stops. Any other failure marks the user in error, releases the lease, and re-raises so the invocation counts as an error.

### Snapshot builder

`WarehouseSnapshotBuilder` is the default `SnapshotBuilder`. It reads the warehouse that `run_sync` just updated and calls `oura_lab.brief.snapshot.build_snapshot`, which reuses the brief engine (frame, indices, verdict, habit and lag tests). The result is checked with `validate_snapshot` before it is returned, so a document that breaks a product rule is never written, and the invocation counts as an error.

| Warehouse | Snapshot |
| --- | --- |
| No valid night | One empty `fatigue` line block with `n` 0 and `early` true, verdict `hold` with a plain line, `meta.quiet` true. |
| 1 to 4 valid nights | The blocks the data supports, each with its exact `n` and `early` true, and no verdict beyond `hold` and a plain line. |
| 5 to 13 valid nights | The engine verdict. Every block with `n` below 14 has `early` true. |
| 14 or more | `fatigue` (line), `stress_balance` (columns), `forest` (bars), `lagmap` (heatmap), and `bands` (stacked sleep stages). `weight` (scatter) appears only when the warehouse has a stored weight. The sync job requests `personal_info` and keeps only `weight`. |

Rules the builder keeps:

- Series carry the latest 90 valid nights. The habit and lag tests read the latest 180 days, which bounds the cost of one run. A block's `n` is the count it carries.
- A missing night stays out of a series or stays `null`. It is never zero. A table or column that is missing is an error, not an empty snapshot.
- There is no private analytics file in the cloud, so sleep targets are a generic 8 hours (`generic_analytics`). Habit tags are never read, so only the structural exposures (any nap, late or long nap, steps above the median) can appear in `forest`. No tag code, name, or comment reaches a snapshot.
- `forest` and `lagmap` stay `early` true, as in the brief. Captions are descriptive and name no cause.
- `domains.sleep` carries the latest 90 valid nights as facts for the hub ([ADR 0019](adr/0019-personal-hub-factual-metrics.md)): total sleep, bedtime start and end with their offset, latency, efficiency, stage minutes, nap count and minutes, the bedtime window Oura reports in `sleep_time`, and the 5 minute hypnogram string for the latest 28 nights. Optional columns that the warehouse lacks leave their keys out, and a night without a value is `null`. It is absent when there is no valid night. `build_snapshot` reads no habit tag for it.
- `domains.night_vitals` carries the latest 90 valid nights of overnight facts for the hub ([ADR 0020](adr/0020-personal-hub-night-vitals.md)): `average_hrv_ms`, `lowest_hr_bpm` with `lowest_hr_at` when the 5 minute series is carried, `average_breath`, and `temperature_deviation_c` with `temperature_trend_deviation_c`. Each metric has a personal band (`*_base_low`, `*_base_high`, the inclusive quartiles) that is `null` below 14 values. The 5 minute overnight HR and HRV series are carried for the latest 14 nights, on the same start as the hypnogram. It reads the primary `long_sleep` record of each day and `daily_readiness`, both inside the existing `daily` scope. A malformed series is left out, and a missing value is `null`. It is absent when there is no valid night. A test keeps the full 90 night fixture, with sleep, night vitals and activity, under 100 KB.
- `domains.activity` carries the latest 90 calendar days of the `daily_activity` row for the hub ([ADR 0021](adr/0021-personal-hub-activity-stress.md)): `step_count`, `active_kcal`, `total_kcal`, `walking_equivalent_m`, the three intensity minutes, `sedentary_min` and `non_wear_min`. A stored step count of 0 is no reading. When the last day is today it is named in `partial_day`. When the warehouse has them it adds the stress minutes the stress block already computes with Oura's `stress_summary`, the `resilience_level`, the `rest_mode_periods` that touch the window, and the 5 minute `class_5_min` string for the latest 14 days. Every part after the activity arrays is optional, and a missing table or column leaves that part out. There is no intraday stress series. It reads only the `daily` scope data already synced. The 90 day fixture carries the domain in about 13 KB, and the full snapshot stays under the 150 KB budget.
- `domains.heart` carries the latest 90 calendar days of awake heart rate, workouts and sessions for the hub ([ADR 0022](adr/0022-personal-hub-workouts-heart.md)). Daily min, max and mean use samples whose source is `awake`, bucketed in America/Mexico_City. Workouts and sessions cover the latest 28 days. The 5 minute curve covers the latest 14 days, and an unrecorded interval stays `null`. Profile weight, when present, labels the Weight card `Oura profile`. Age, height, biological sex and email are dropped before storage. SpO2, heart health, tags and the ring are not read into this snapshot.
- `generated_at` comes from the injected clock, in UTC. `ranges` is not written, because the longer windows are not served yet.

`FixtureSnapshotBuilder` stays for tests of the deployed wiring. It is used only when `OURA_LAB_SNAPSHOT_BUILDER=fixture` is set together with `OURA_LAB_SNAPSHOT_FIXTURE`. The stack sets neither, and the sync image carries no fixture.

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

## AWS adapters

`src/oura_lab/backend/aws/` implements the ports with boto3. Each adapter takes a client in its constructor, so a test passes a client with a `botocore.stub.Stubber` and no credential, no network.

| Module | Port | Notes |
| --- | --- | --- |
| `s3_store.py` | `SnapshotStore` | Keys come from `keys.py`. The warehouse streams to and from a file. `delete_all` lists versions and delete markers under the user prefix and deletes them in batches of 1000, and fails when S3 reports an error for a key. |
| `dynamodb_table.py` | `UserTable` | One table, `pk` and `sk` strings. Writes that update a user are conditional on the profile existing. The lease is a conditional put that succeeds on a missing or expired item, and release is conditional on the owner. A consumed `state` is a `delete_item` that returns the old item, so it is single use. |
| `secrets_vault.py` | `TokenVault`, `AppCredentials` | One secret per user holds the token pair. The Oura app secret is JSON with `client_id` and `client_secret`. A missing value is an error, never an empty string. |
| `cognito.py` | `AccountDirectory` | `AdminDeleteUser` by `sub`. An unknown user is a no-op. |
| `wiring.py` | none | Reads the environment variables below, builds the clients, and prints the log line. |
| `lambda_api_read.py`, `lambda_connect.py`, `lambda_delete.py`, `lambda_sync.py` | none | `lambda_handler(event, context)` for each function. Dependencies are built once per container. `api-read` builds no vault and imports no DuckDB. |

Entrypoint environment variables are set by the stack. They are names and prefixes, never a secret value.

| Variable | Meaning |
| --- | --- |
| `OURA_LAB_TABLE_NAME` | The user table. |
| `OURA_LAB_BUCKET_NAME` | The data bucket. |
| `OURA_LAB_USER_POOL_ID` | The user pool, for account deletion. Set on `me-delete` only. |
| `OURA_LAB_ENV_NAME` | `dev` or `prod`. Used for tags on created secrets. |
| `OURA_LAB_SNAPSHOT_BUILDER` | Optional, `sync` only. `warehouse` (the default) or `fixture`. The stack does not set it. |
| `OURA_LAB_SNAPSHOT_FIXTURE` | Path of a synthetic snapshot. Read only when the builder is `fixture`. The stack does not set it. |

The settings in [Configuration](#configuration) are set by the stack too. The salt, the two redirect URIs, and the Cognito callback are CloudFormation parameters with no default.

## Stack

`infra/` is a CDK app in Python. One stack per environment, `oura-lab-dev` and `oura-lab-prod`, region `us-east-1`, account taken from the deployment context at deploy time. Synthesis does no lookup and reads no credential. Every resource has the tags `project=oura-lab` and `env`.

| Area | Resources |
| --- | --- |
| Storage | S3 bucket (private, versioned, SSE-S3, TLS only), DynamoDB table with TTL on `expires_at` and AWS-owned encryption. `prod` retains both on stack deletion, `dev` destroys them. |
| Secrets | A Secrets Manager secret for the Oura app credentials. Per-user token secrets are created by the connect Lambda under `oura-lab/{env}/users/{sub}/`. |
| Auth | Cognito user pool on the Essentials tier, one app client with the authorization code flow and PKCE, no client secret, no password flows. A Cognito Hosted UI domain, `{resource prefix}-{account id}`, built from the stack prefix and the `AWS::AccountId` token, so no account id or domain is written in the repository. The stack exports its base URL as the `CognitoDomain` output. MFA is off unless the context says otherwise. |
| API | HTTP API with a JWT authorizer on every route except the Oura callback. Default throttle of 5 requests per second, burst 10. |
| Compute | Three zip Lambdas (`api-read`, `oura-connect`, `me-delete`, 256 MB, 10 s) and a container image Lambda (`sync`, 2048 MB, 5 min, no reserved concurrency by default). All arm64, Python 3.13, one log group each with 14 day retention, one role each. |
| Schedule | One EventBridge Scheduler schedule per configured user, every `sync_rate_hours` hours (12 by default, set per environment in the deployment context), disabled unless the context enables it. `dev` schedules a synthetic user only. `prod` has no user until one is configured privately. |
| Alarms | Sync errors, sync invocations per day, and API 4xx, to one SNS topic. |
| Cost | A monthly budget with alert levels, and a budget action that attaches a deny policy to the sync role at 100 percent of actual cost. |

Deployment parameters (CloudFormation, no defaults, `LogSalt` is `NoEcho`): `LogSalt`, `AppReturnUri`, `OuraRedirectUri`, `CognitoCallbackUri`, `BudgetAlertEmail`. Tunable values are CDK context keys read by `infra/oura_lab_backend/config.py`: `env`, `sync_subs`, `schedule_enabled`, `sync_rate_hours`, `mfa`, `table_billing`, `table_read_units`, `table_write_units`, `sync_daily_invocation_limit`, `api_client_error_threshold`, `throttle_rate_limit`, `throttle_burst_limit`, `consent_text_version`, `oura_scopes`, and `budget_limit_usd`.

Commands, from `infra/` and with no AWS credential set:

```
uv run npx --yes aws-cdk@2.1151.0 synth -c env=dev --quiet
uv run npx --yes aws-cdk@2.1151.0 synth -c env=prod --quiet
```

The stack outputs are `ApiEndpoint`, `UserPoolId`, `UserPoolClientId`, `CognitoDomain`, `DataBucketName`, `TableName`, and `SyncFunctionName`. The app opens `{CognitoDomain}/oauth2/authorize` with an S256 challenge and exchanges the code at `{CognitoDomain}/oauth2/token`.

Deployment is done by the workflow in the section below, not by running `cdk deploy` from a workstation.

Reserved concurrency on `sync` is optional. `EnvironmentConfig.sync_reserved_concurrency` is `None` for `dev` and `prod`, so the template has no `ReservedConcurrentExecutions`. An account with the default Lambda quota of 10 concurrent executions cannot reserve any, because Lambda keeps 10 unreserved. Set the field to 1 once the account quota is above 10. Without it, the single-writer guarantee rests on the DynamoDB lease, and the other caps stay in place: the Scheduler has `maximum_retry_attempts=0`, `SyncInvocationsAlarm` watches daily invocations, and the budget action still attaches the deny policy to the sync role.

The `sync` image is built from `infra/sync/Dockerfile` with the repository root as the context. The root `.dockerignore` is an allow-list. The image installs the locked runtime dependencies with hashes, and installs the package without dependencies. It carries no snapshot fixture.

## IAM

Each function has its own role. No statement uses a bare `*` resource. A tested rule fails on one.

| Role | Allowed | Scope |
| --- | --- | --- |
| `api-read` | `s3:GetObject`, `s3:ListBucket` | Snapshot keys only (`users/*/snapshots/*`). |
| | `dynamodb:GetItem` | The table, with the leading key condition `USER#*`. |
| `oura-connect` | `dynamodb:GetItem`, `PutItem`, `UpdateItem`, `DeleteItem` | The table. |
| | `secretsmanager:GetSecretValue` | The app secret. |
| | `secretsmanager:CreateSecret`, `GetSecretValue`, `PutSecretValue`, `TagResource` | `oura-lab/{env}/users/*`. |
| `me-delete` | `s3:DeleteObject`, `DeleteObjectVersion`, `s3:ListBucketVersions` | The user prefix of the bucket. |
| | `dynamodb:Query`, `UpdateItem`, `DeleteItem` | The table. |
| | `secretsmanager:GetSecretValue`, `DeleteSecret` | `oura-lab/{env}/users/*`. |
| | `cognito-idp:AdminDeleteUser` | The user pool. |
| `sync` | `s3:GetObject`, `PutObject`, `s3:ListBucket` | `users/*` in the bucket. |
| | `dynamodb:GetItem`, `PutItem`, `UpdateItem` | The table. |
| | `secretsmanager:GetSecretValue`, `PutSecretValue` | `oura-lab/{env}/users/*`. |
| | `secretsmanager:GetSecretValue` | The app secret. |

`api-read` has no secret permission and no write permission. The `*` inside an ARN is a prefix match, for example `users/*/snapshots/*`. The code reads the user from the `sub` only, so these prefixes narrow what a bug could reach but are not the isolation boundary.

## CI and deploy workflow

The `infra` job in `ci.yml` runs the cloud literal check, the template tests, a synth of both environments with no credential, a clean tree check, and a build of the sync image. It has no `id-token` permission, and a test fails if any job in `ci.yml` asks for one.

`scripts/check_cloud_literals.py` scans `infra/`, `.github/workflows/`, and `src/oura_lab/backend/aws/` for account ids, ARNs with an account id, Cognito pool ids, and domain names. It never prints the matched value.

`.github/workflows/deploy.yml` is enabled for `dev` (step 7f-2) and `prod` (step 7g). It runs on `workflow_dispatch` only and has no job condition on the environment. The job declares `environment: ${{ inputs.environment }}`, so GitHub injects that environment's secrets and variables and the OIDC token carries the `sub` claim for the selected environment of this repository. The required reviewers of the `prod` GitHub environment gate production deployments. The role comes from the repository variable `AWS_DEPLOY_ROLE_ARN`, and the account id is masked in the logs. Each environment holds the secrets `LOG_SALT` and `BUDGET_ALERT_EMAIL` and the variables `APP_RETURN_URI`, `COGNITO_CALLBACK_URI`, and `OURA_REDIRECT_URI`. The deploy step reads them through step `env` and passes them as the CloudFormation parameters `LogSalt`, `BudgetAlertEmail`, `AppReturnUri`, `CognitoCallbackUri`, and `OuraRedirectUri`, with `--require-approval never`. The optional environment variables `SYNC_SUBS`, `SCHEDULE_ENABLED`, `SYNC_RATE_HOURS`, and `SYNC_DAILY_INVOCATION_LIMIT` become the CDK context `sync_subs`, `schedule_enabled`, `sync_rate_hours` (default 12), and `sync_daily_invocation_limit` (default 6) only when they are not empty, so an environment that leaves them unset deploys with the stack defaults. Creating the OIDC provider, the role, and the environment values is done outside this repository.

## Known limits

- A delete does not wait for a running sync. A sync that holds the lease can upload a warehouse after the delete. Closing that gap needs the delete to take the lease or a tombstone.
- Pending OAuth `state` items are keyed by the state value, so deleting a user's items does not remove them. They expire by TTL. The callback re-checks consent, so a flow started before a delete stores nothing.
- `days` on `GET /v1/blocks/{id}` is accepted and ignored. The stored block is returned unchanged.
- A backfill too long for one run is not handled.
- The template tests do not prove the IAM conditions, the budget action, the Cognito Essentials settings, or the Scheduler targets against AWS. Only a real deploy through the workflow exercises them.
- The sync image is built in CI. It was not built on the machine that wrote this step.
- The image uses the boto3 of the Lambda base image, not the pinned development version.
- The snapshot is built in the sync Lambda from the warehouse. A very long history makes one run slower, and the initial backfill is a single invocation: one too long for the Lambda timeout is still not handled, and nothing is uploaded until the run finishes, so the next run starts the backfill again.
- Cognito Hosted UI domain prefixes are unique per region. The prefix is the resource prefix plus the account id, so a collision is unlikely and would fail the deploy rather than reuse another domain.

## Next steps

The `dev` and `prod` stacks are deployed (steps 7f-2 and the `prod` deploy), always through the workflow, with the `prod` environment gated by its required reviewers. Step 7g, the release, is pending, and phase 7 stays open.
