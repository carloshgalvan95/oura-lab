# 0012. Phase 7 backend on AWS

- Status: Proposed
- Date: 2026-12-01

## Context

The backend has to do four jobs for every user: hold the Oura app credentials and each user's tokens, sync and analyze that user's data, serve chart-ready snapshots to the clients in [ADR 0011](0011-phase-7-platform-and-api-contract.md). Hosting the PWA is a later increment, because the Android app comes first and the PWA is built only after the look is final. It runs in my existing AWS account. I accept a cost of cents to a few dollars per month ([ADR 0014](0014-phase-7-cost-model-and-guardrails.md)), and I want it to be portfolio-grade.

Facts I read on 2026-12-01:

- An Oura API application is limited to 10 users until Oura approves it. Each user authorizes with her own Oura account through OAuth2. PKCE with `S256` is recommended. The refresh token is single use, so it is invalidated after one refresh. The client secret must stay on a server. Sources: [Oura authentication docs](https://cloud.ouraring.com/docs/authentication), [Oura getting started](https://cloud.ouraring.com/docs), [Oura API v2 docs](https://cloud.ouraring.com/v2/docs).
- Lambda lists a 30 minute maximum timeout, 128 MB to 10,240 MB of memory, `/tmp` from 512 MB to 10,240 MB, and a 10 GB container image limit ([Lambda quotas](https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html)).
- The analytics store is DuckDB used from Python ([ADR 0002](0002-evolve-python-duckdb-pipeline.md)). The brief engine runs without a model ([ADR 0006](0006-brief-inference.md)).
- I have one Oura app registration. The Oura agreement forbids using one credential for more than one application or service ([ADR 0013](0013-phase-7-privacy-boundary-and-multi-user.md)). Because refresh tokens are single use, the current local pipeline and the cloud backend cannot both refresh the same user's tokens.

## Decision

Region `us-east-1`, which is the region whose prices I priced. Everything is serverless and defined as code.

```
 Android app (phase 1)        PWA (later increment, see "PWA hosting")
   |  HTTPS, Cognito access token
   v
 API Gateway HTTP API (JWT authorizer = Cognito)
   |-- Lambda api-read    : GET /v1/snapshot/latest, /v1/status, /v1/me/consent
   |-- Lambda oura-connect: POST /v1/oura/connect, GET /oauth/oura/callback
   |-- Lambda me-delete   : DELETE /v1/me/data, POST /v1/me/disconnect

 EventBridge Scheduler --> Lambda sync (container image, DuckDB + oura-lab package)
                              |-- reads/writes S3 private bucket (per user prefix)
                              |-- reads/writes Secrets Manager (tokens)
                              |-- reads/writes DynamoDB (users, consent, lock, oauth state)
                              |-- calls the Oura API
```

- **Sync and analytics: DuckDB in a container image Lambda**, started by EventBridge Scheduler once per user per run. The function downloads that user's DuckDB file from S3 to `/tmp`, runs the incremental sync and the deterministic analytics, writes the new snapshot JSON, and uploads the file back. A lease item in DynamoDB plus reserved concurrency of 1 on `sync` gives one writer at a time, which also protects the single-use refresh token. A backfill that does not fit in one run is split by date range and re-invoked. If a run ever needs more than the Lambda limits, the same image can run as a Fargate task. I priced that fallback ([ADR 0014](0014-phase-7-cost-model-and-guardrails.md)).
- **Storage.** One private S3 bucket with Block Public Access, default encryption, and versioning. Keys are `users/{cognito_sub}/warehouse.duckdb` and `users/{cognito_sub}/snapshots/...`. One DynamoDB table for user records, consent records, the lease, and OAuth `state` with a TTL. DynamoDB point-in-time recovery stays off for user data so deletion deadlines can be met ([ADR 0013](0013-phase-7-privacy-boundary-and-multi-user.md)).
- **Auth: Amazon Cognito Essentials.** This tier is decided. Self sign-up is off. I create each account myself, so the user count stays at or below the Oura limit of 10. The app client is a public client using the authorization code flow with PKCE, in the system browser. TOTP MFA is a goal if Essentials supports it. I have not verified that. The API uses an HTTP API JWT authorizer, and handlers take the user from the verified `sub` claim, never from a path or a body.
- **API: API Gateway HTTP API** (cheaper per request than REST on the pricing page) with Lambda handlers. The OpenAPI file in the repository is the contract from ADR 0011. Default throttling is set low.
- **Android client.** As decided in [ADR 0011](0011-phase-7-platform-and-api-contract.md), I draw the charts on the Compose canvas, and I install a signed release build on my own phone. There is no store.
- **Oura connect flow.** The client calls `POST /v1/oura/connect`. The backend creates a random `state` and a PKCE verifier, stores them with a short TTL bound to the `sub`, and returns the Oura authorize URL. The Oura redirect lands on the backend callback over HTTPS. The backend validates `state`, exchanges the code with the client secret, stores the tokens, and sends the app back with a custom URI scheme. That scheme is the first return path. The callback URL must be registered with Oura. A custom domain is not priced. The PWA will reuse the same callback with a different final redirect.
- **Token storage: AWS Secrets Manager.** One secret holds the Oura client id and secret. One secret per user holds that user's token pair. Only `sync`, `oura-connect`, and `me-delete` may read or write them. `api-read` has no access. `sync` refreshes only when the access token is near expiry, and it writes the new pair back before it does anything else. If a refresh response is lost, the user is marked `needs_reauth` and reauthorizes once.
- **Keys.** Phase 1 holds only my data, so it uses AWS managed encryption and has no customer managed KMS key. I add one customer managed key for the bucket, the table, and the secrets before the second user's data lands. The key gives a separate audit trail and a way to disable access at once. Its price is in [ADR 0014](0014-phase-7-cost-model-and-guardrails.md). The first two rotations each add a monthly fee.
- **PWA hosting (deferred).** Not built in phase 1. When the look is final and the PWA exists ([ADR 0011](0011-phase-7-platform-and-api-contract.md)), hosting is a private S3 bucket behind CloudFront with origin access control, a response headers policy for CSP and related headers, and the default CloudFront domain at first. The PWA calls the API either through a CloudFront path to the same API (same origin, no CORS) or directly with CORS enabled on the HTTP API. That choice is made then. A custom domain is optional and I have not priced it. Its cost is a separate increment in [ADR 0014](0014-phase-7-cost-model-and-guardrails.md).
- **IaC: AWS CDK in Python.** This is decided. It is the same language as the pipeline. `cdk diff` runs in CI. A deploy runs through GitHub Actions with OIDC federation to a deploy role, so no long-lived keys exist, and it needs a manual approval. No account id, ARN, or domain is committed.
- **Environments.** One AWS account, two stacks. `dev` and `prod` carry environment names on every resource. `dev` uses synthetic data and a fake Oura server and never holds real credentials or real data. `prod` holds real data only. A separate production account is stronger. I will revisit that before the second user's data lands, and I will not split the account in phase 1.
- **Observability.** Structured logs with a 14 day retention. Logs never contain tokens or health values, and a test enforces it. Alarms on sync failure, authorizer errors, and a budget (see ADR 0014).
- **Cutover from the bridge.** Because of the single-use refresh tokens and the one-credential rule, I stop the local sync first, then authorize in the cloud. I do not run both against the same user in parallel. The local pipeline keeps its history, and the cloud backfills from the Oura API.
- **Order of work.** Nothing is created in AWS until I approve. Steps: (1) the data contract and the visual contract with synthetic fixtures, and the Android app against a local mock; (2) a `dev` stack with synthetic data only; (3) `prod` for me alone, after the cutover below, still with no customer managed key; (4) I iterate on the look until I declare the look final; (5) I build the PWA against the same contract and goldens and add the hosting increment; (6) I use the PWA myself; (7) I add one customer managed KMS key, then the second user joins after her consent ([ADR 0013](0013-phase-7-privacy-boundary-and-multi-user.md)). Steps 5 to 7 do not start before step 4.

## Consequences

- Phase 1 has one user, no web hosting, and no customer managed KMS key, because it holds only my data. The stack is smaller: no CloudFront and no PWA bucket. I add the key before the second user's data lands. The PWA hosting, the key, and the second user are costed as later increments ([ADR 0014](0014-phase-7-cost-model-and-guardrails.md)).
- The per-user cost is mostly a fixed fee for a secret, not usage. Usage is cents ([ADR 0014](0014-phase-7-cost-model-and-guardrails.md)).
- DuckDB stays the one analytical store, so SQL and analytics code are the same locally and in the cloud. A single writer per file is part of the design, not an accident.
- The warehouse file is copied per run. This is fine while a file stays well under the `/tmp` limit. A file past about 1 GB is my signal to revisit the design with a new ADR.
- Cold starts of a container Lambda affect only sync and the first read after idle. I accept that for a personal-scale app.
- I will not add a database server, a VPC, a NAT gateway, a WebSocket API, or a queue in v1.
- API Gateway is called directly by the Android app in phase 1. If the PWA later uses a different origin, CORS is added then.
- The Oura API is called only from the backend. No client ever sees a secret or a token.

## Risks

- The 10 user cap limits how far this can grow. This app is for me and one other person, so I do not plan to ask Oura for approval.
- A bug in a handler that trusts the wrong id leaks one user's data to another. Mitigation in [ADR 0013](0013-phase-7-privacy-boundary-and-multi-user.md).
- Reserved concurrency of 1 on `sync` caps parallel users. With 10 users and a few runs a day, runs queue and still finish.
- IaC mistakes can expose a bucket. Block Public Access, a policy test in CI, and a synthetic-data `dev` stack catch most of them.
- The Oura agreement limits retention and AI use. I accept that risk ([ADR 0013](0013-phase-7-privacy-boundary-and-multi-user.md)). Retention stays a per-user setting so I can shorten it without a redesign.

## Rollback

No resource exists until I approve the first deploy. After that, `cdk destroy` of a stack plus the teardown list in ADR 0014 removes everything. Data buckets use a retain policy in `prod`, so a teardown empties and deletes them as an explicit step. The local pipeline stays my fallback until the cloud backend has run cleanly for a full period I choose.

## Alternatives considered

- **Fargate scheduled task for sync.** No Lambda time limit, but a networking choice (public IP or a NAT gateway), slower starts, and more moving parts. Kept as the fallback for a long backfill.
- **Always-on small server (EC2 or Lightsail).** Rejected. It needs patching and a monthly floor, and I did not price it.
- **Aurora or RDS Postgres.** Rejected. It contradicts [ADR 0002](0002-evolve-python-duckdb-pipeline.md) and carries a monthly floor I did not price.
- **Athena over Parquet in S3.** Rejected for v1. It would mean rewriting the analytics, and I did not price it.
- **Per-user tokens in DynamoDB, encrypted with a KMS key.** Cheaper per user beyond a few users, but it means custom crypto code and key policy to maintain. Secrets Manager gives versioning, IAM, and audit out of the box.
- **SSM Parameter Store SecureString for tokens.** I did not price it. I will check it before I commit to Secrets Manager.
- **Terraform or OpenTofu, SAM, Pulumi.** Terraform is better known in job listings. I choose CDK in Python. It keeps one language and has strong constructs for these services.
- **Build the PWA hosting in phase 1.** Rejected. The PWA starts after the look is final. Nothing hosts static files before then, so nothing is paid for.
- **REST API instead of HTTP API.** Rejected. Higher price per request and I do not need its extra features.
