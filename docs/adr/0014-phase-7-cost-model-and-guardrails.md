# 0014. Phase 7 cost model, budget guardrail, and teardown

- Status: Proposed
- Date: 2026-12-01

## Context

I accept a cost of cents to a few dollars per month for the backend in [ADR 0012](0012-phase-7-aws-backend.md). The build order in [ADR 0011](0011-phase-7-platform-and-api-contract.md) is Android first, so phase 1 is costed for Android only, and the PWA hosting and the second user are shown as later increments. I want the estimate to come from prices I can point at, with every assumption written down, and I want a limit that warns me early and a way to remove everything.

How I read prices on 2026-12-01. The unit prices on the aws.amazon.com pricing pages are filled in by a script, so a plain page fetch shows placeholders for many of them. For every unit price I used AWS's own Price List files for `us-east-1`, linked below with their publication dates. I used the pricing pages for free tier text and for worked examples, and I checked the page examples against the Price List where they overlap. All prices are USD per month in `us-east-1` before tax. A number I could not read is marked unverified and is not used in any total.

| Item | Price used | Source (read 2026-12-01) |
| --- | --- | --- |
| Lambda duration, arm64 | 0.0000133334 per GB-second (first 7.5 billion) | [page](https://aws.amazon.com/lambda/pricing/) example; [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSLambda/current/us-east-1/index.json), published 2026-11-25 |
| Lambda duration, x86 | 0.0000166667 per GB-second (first 6 billion) | same |
| Lambda requests | 0.20 per million | same |
| API Gateway HTTP API | 1.00 per million (first 300 million) | [page](https://aws.amazon.com/api-gateway/pricing/) example; [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonApiGateway/current/us-east-1/index.json), published 2026-11-23 |
| API Gateway REST API (not used) | 3.50 per million | same |
| API Gateway data out | 0.09 per GB | page worked example only |
| S3 Standard storage | 0.023 per GB-month (first 50 TB) | [page](https://aws.amazon.com/s3/pricing/); [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/us-east-1/index.json), published 2026-11-29 |
| S3 PUT, COPY, POST, LIST | 0.005 per 1,000 | same |
| S3 GET and others | 0.004 per 10,000 | same |
| DynamoDB on-demand write, read | 0.625 and 0.125 per million | [page](https://aws.amazon.com/dynamodb/pricing/); [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonDynamoDB/current/us-east-1/index.json), published 2026-11-25 |
| DynamoDB storage | 0.25 per GB-month beyond 25 GB | page example and Price List |
| Cognito Essentials | 0.015 per MAU above 10,000 MAU | [page](https://aws.amazon.com/cognito/pricing/) example; [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCognito/current/us-east-1/index.json), published 2026-11-19 |
| Secrets Manager | 0.40 per secret per month; 0.05 per 10,000 API calls | [page](https://aws.amazon.com/secrets-manager/pricing/) examples; [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSSecretsManager/current/us-east-1/index.json), published 2026-11-25 |
| KMS customer managed key | 1.00 per key per month; first and second rotation add 1.00 per month each | [page](https://aws.amazon.com/kms/pricing/) |
| KMS requests | 0.03 per 10,000 after 20,000 free per month | page for the free tier; [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/awskms/current/us-east-1/index.json), published 2026-11-25 |
| CloudWatch logs ingest, storage | 0.50 per GB; 0.03 per GB-month | [page](https://aws.amazon.com/cloudwatch/pricing/); [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCloudWatch/current/us-east-1/index.json), published 2026-11-25 |
| CloudWatch standard alarm | 0.10 per alarm per month | same |
| ECR storage | 0.10 per GB-month | [page](https://aws.amazon.com/ecr/pricing/); [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECR/current/us-east-1/index.json), published 2026-11-27 |
| CloudFront Free flat-rate plan | 0 per month, 1M requests, 100 GB transfer, 5 GB included S3 storage | [page](https://aws.amazon.com/cloudfront/pricing/) plan table |
| AWS Budgets | Monitoring and notifications free; first two action-enabled budgets free; 0.10 per day for each beyond | [page](https://aws.amazon.com/aws-cost-management/aws-budgets/pricing/) |
| Fargate (fallback only) | 0.04048 per vCPU-hour; 0.004445 per GB-hour | [Price List](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECS/current/us-east-1/index.json), published 2026-11-25 |

**Unverified, and not used in any total:** CloudFront pay-as-you-go unit rates and any Free plan conditions beyond the plan table; internet data transfer out rates beyond the single API Gateway page example; any S3 free tier (the S3 page I read lists none); an ECR free tier; Cognito managed login, email, and SMS charges; domain registration and Route 53; NAT gateway; SSM Parameter Store; GuardDuty or other security services; taxes.

## Decision

**Free tier items, by how long they last.**

| Kind | Items | What I read |
| --- | --- | --- |
| Page says it does not expire | Cognito: 10,000 MAU for Lite and Essentials ([page](https://aws.amazon.com/cognito/pricing/)) | Explicit |
| Monthly allowance with no time limit on the page | DynamoDB provisioned capacity 25 RCU, 25 WCU, 25 GB (the extra 15 GB transfer is only for the first 12 months); Lambda 1M requests and 400,000 GB-seconds; KMS 20,000 requests; CloudWatch free tier (5 GB logs, 10 alarms, 3 dashboards); Budgets monitoring | The page gives no end date. The free tier [FAQ](https://aws.amazon.com/free/free-tier-faqs/) says over 30 services are always free for all customers, but the text I read does not name them. I treat these as unverified for expiry. |
| Time limited, new customers only | API Gateway: 1M HTTP API calls per month for 12 months. New account credits: up to 200 USD, with the free plan lasting 6 months and credits expiring 12 months after account creation. | Page text. My account is not new, so I assume none of this applies. |
| No free tier found | Secrets Manager (the page offers only the new account credits), S3, ECR, customer managed KMS key, API Gateway data transfer | Priced in full |

DynamoDB's free tier applies to provisioned capacity, not on-demand. In scenario A I use a small provisioned table (5 RCU and 5 WCU, inside the 25 and 25 free). In B and C I use on-demand with no free tier, which costs less than provisioned at list price for this load.

**Phases that change the bill.** The build order is in [ADR 0011](0011-phase-7-platform-and-api-contract.md). The totals are split to match it.

1. **Phase 1: Android only, one user (me).** No CloudFront, no PWA bucket, and no customer managed KMS key. Phase 1 holds only my data. The Android app calls API Gateway directly.
2. **Later increment 1: PWA hosting.** S3 assets and the CloudFront Free flat-rate plan. Built only after the look is final.
3. **Later increment 2: the second user and one customer managed KMS key.** I add the key before her data lands. The step also adds one Cognito user, one token secret, and more usage. She joins only after the PWA exists and I have tested it.

**Scenarios.** Each is a calculation I ran from the unit prices above, not a quote. `cost_model.py` in this folder reproduces every number.

| Assumption | P1-A: phase 1, free tiers | P1-B: phase 1, no free tier | P2-A: end state, free tiers | P2-B: end state, no free tier | C: worst realistic |
| --- | --- | --- | --- | --- | --- |
| Users | 1 | 1 | 2 | 2 | 10 (the Oura cap before approval) |
| Clients | Android | Android | Android and PWA | Android and PWA | Android and PWA |
| Sync runs per user per day | 2 | 2 | 2 | 2 | 6 |
| Seconds and memory per sync run (a guess, not measured) | 90 s, 2 GB, arm64 | same | same | same | 300 s, 4 GB, x86 |
| App API calls per user per day | 60 | 60 | 60 | 60 | 200 |
| Read handler | 256 MB, 200 ms | same | same | same | same |
| Response size per call | 100 KB | 100 KB | 100 KB | 100 KB | 300 KB |
| S3 user data stored, including versions | 0.5 GB | 0.5 GB | 1 GB | 1 GB | 10 GB |
| S3 PUT, GET per month (user data) | 1,000 and 10,000 | same | 2,000 and 20,000 | same | 20,000 and 500,000 |
| PWA assets in S3 | none | none | 10 MB, 10,000 GET | same | same |
| DynamoDB writes, reads per month | 5,000 and 15,000 | same | 10,000 and 30,000 | same | 200,000 and 600,000 |
| Secrets (app plus one per user) | 2 | 2 | 3 | 3 | 11 |
| Secrets API calls per month | 1,000 | 1,000 | 2,000 | 2,000 | 100,000 |
| KMS key | none | none | 1.0, 20,000 requests | same | 3.0 (key plus two rotations), 500,000 requests |
| Logs ingested per month | 0.025 GB | 0.025 GB | 0.05 GB | 0.05 GB | 5 GB |
| CloudWatch alarms | 3 | 3 | 3 | 3 | 10 |
| ECR image storage | 1 GB | 1 GB | 1 GB | 1 GB | 3 GB |
| Free tiers | Lambda, DynamoDB, Cognito, CloudWatch | none | Lambda, DynamoDB, Cognito, KMS requests, CloudWatch | none | none |

| Line (USD per month) | P1-A | P1-B | P2-A | P2-B | C |
| --- | --- | --- | --- | --- | --- |
| Lambda: sync and read handlers | 0.0 | 0.1456 | 0.0 | 0.2912 | 36.0625 |
| API Gateway HTTP API: requests | 0.0021 | 0.0021 | 0.0039 | 0.0039 | 0.0603 |
| API Gateway: data transfer out | 0.0158 | 0.0158 | 0.0316 | 0.0316 | 1.582 |
| S3: user data storage and requests | 0.0205 | 0.0205 | 0.041 | 0.041 | 0.53 |
| S3: PWA assets | 0.0 | 0.0 | 0.0042 | 0.0042 | 0.0042 |
| DynamoDB | 0.0 | 0.0063 | 0.0 | 0.0125 | 0.225 |
| Cognito (Essentials) | 0.0 | 0.015 | 0.0 | 0.03 | 0.15 |
| Secrets Manager: secrets and API calls | 0.805 | 0.805 | 1.21 | 1.21 | 4.9 |
| KMS: customer managed key and requests | 0.0 | 0.0 | 1.0 | 1.06 | 4.5 |
| CloudWatch: logs, 14 day storage, alarms | 0.0 | 0.3129 | 0.0 | 0.3257 | 3.57 |
| ECR: container image storage | 0.1 | 0.1 | 0.1 | 0.1 | 0.3 |
| CloudFront Free flat-rate plan | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| AWS Budgets monitoring | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| **Total per month** | **0.94** | **1.42** | **2.39** | **3.11** | **51.88** |

**Increments, from the table above.**

| Step | Adds, free tiers (A) | Adds, no free tier (B) |
| --- | --- | --- |
| Phase 1 total, Android only, one user, no customer managed key | 0.94 | 1.42 |
| Increment 1: PWA hosting (S3 assets, CloudFront Free plan) | 0.0042 | 0.0042 |
| Increment 2: the second user and the customer managed key | 1.4458 | 1.6858 |
| End state, two users, both clients, with the key | 2.39 | 3.11 |

- Phase 1 is 0.94 USD per month with free tiers applied (P1-A) and 1.42 USD with no free tier (P1-B). The KMS line in both columns is 0.0.
- Increment 1 is the PWA asset line, 0.0042 in P2-A and in P2-B. Increment 2 is 1.4458 (A) and 1.6858 (B), from the printed totals minus phase 1 minus that PWA line. The end state is 2.39 (A) and 3.11 (B).
- In P1-B, Secrets Manager is 0.805 and ECR is 0.1. In P2-B the KMS line is 1.06, Secrets Manager is 1.21, and ECR is 0.1. The key is not in phase 1. [ADR 0012](0012-phase-7-aws-backend.md) adds it before the second user's data lands.
- C is a stress case with the sync run sized ten times larger than my guess. It is a ceiling for planning, not a prediction. Its Lambda line is 36.0625 of the 51.88 total, so the real number to measure is sync time per run.
- The sync run seconds are the weakest assumption. I will measure them on synthetic data in `dev` before I trust any column.
- If a run ever needs Fargate, 120 runs a month at 1 vCPU, 2 GB, 5 minutes each is 0.4937 USD in compute, before any networking charge, which is unverified.

**Runaway ceiling.** One execution environment busy for a full 30 day month costs `2,592,000 s x memory x rate`. For the 2 GB arm64 `sync` function the script prints 69.12034560000001 USD. For a function at the 10 GB maximum on x86 it prints 432.00086400000004 USD. This is why `sync` has a fixed memory, reserved concurrency of 1, a 5 minute timeout, and a scheduler with a fixed rate and no automatic retry loop. These are caps built into the design. The budget below is only a warning.

**Budget guardrail.**

- One AWS Budgets monthly cost budget for the account, with a limit of 10 USD, set above the 3.11 end state in P2-B. Email alerts at 50 percent (5 USD) and 80 percent (8 USD) of actual cost, and at 100 percent of forecast and of actual cost.
- A second early warning at 5 USD forecast, so a bad trend shows up before the limit.
- One budget action at 100 percent of actual: attach an IAM deny policy to the `sync` role so it stops reading secrets and calling Oura. It uses one of the two action-enabled budgets that the page lists as free.
- I do not treat the budget as a hard cap. Billing data updates with a delay that I have not verified, so a spike can pass the limit before an alert arrives. The hard limits are the design caps above.
- CloudWatch alarms on `sync` errors and on invocation count above the expected daily number.
- Every resource carries the tags `project=oura-lab` and `env`. A Cost Explorer view grouped by those tags is how I check the first bill against this model.

**Teardown plan.** Run per environment, `dev` first.

1. Disconnect every user and have each one export what she wants. Delete user data as in [ADR 0013](0013-phase-7-privacy-boundary-and-multi-user.md).
2. Stop the scheduler and set the `sync` concurrency to 0.
3. Empty the S3 buckets, including all object versions, and the ECR repository.
4. `cdk destroy` the stack. Buckets use a retain policy in `prod`, so delete them by hand after they are empty.
5. Delete the Secrets Manager secrets with no recovery window, and schedule the KMS key for deletion. I will read the waiting period and its cost in the AWS docs before I do it, because I did not verify it.
6. If the PWA increment exists, disable and then delete the CloudFront distribution. Delete the Cognito user pool and the CloudWatch log groups.
7. Remove the CDK bootstrap resources in the account if no other project uses them.
8. Delete the budget last, one month after the teardown, once the bill shows zero for these tags.
9. List remaining resources by tag with the Resource Groups tagging API to confirm nothing is left.

## Consequences

- I can quote a cost with sources and a date, and I can re-run the same calculation when prices change. I will re-read the sources before each phase gate and record the date.
- Fixed fees decide the bill at this scale. Each added user adds one token secret at 0.40 USD per month. Increment 2 also adds the customer managed key, so that step is 1.4458 (A) and 1.6858 (B).
- Deferring the PWA hosting defers the 0.0042 asset line, so the order of the build barely moves the bill. It moves the effort and the exposure: no static hosting and no second person's data exist until the look is final.
- The budget warns and one action stops the sync. The architecture is what limits the maximum spend.
- Scenario C shows the project does not stay near cents if a sync run becomes ten times heavier. Measuring sync time is a gate before the second user.
- I will not create any AWS resource, including the budget, until I approve it. The PWA increment and the second user each need their own approval.

## Risks

- A price changes, a free tier changes, or my account turns out to be on terms I did not read. I re-check with the sources above.
- The sync time and warehouse size guesses are wrong. I measure them in `dev` first.
- A forgotten resource keeps billing. The tags and the teardown list exist for this.
- An alert goes to an inbox I do not watch. The budget email goes to an address I read daily.
- Unverified items add cost I did not count, such as a domain, Cognito email, or security services for the Oura security clauses.

## Rollback

The model is a document. If real bills exceed scenario B by a wide margin, I stop `sync` with the budget action, compare the bill with this model by tag, and either fix the cause or run the teardown plan.

## Alternatives considered

- **Per-user tokens in DynamoDB encrypted by one KMS key.** The monthly fee stops growing per user, but it needs custom code and key policy. For two users the saving is small. I may revisit it near ten users.
- **No customer managed KMS key after phase 1.** Phase 1 already has none. Leaving the key out of the end state would drop the KMS line, 1.0 in P2-A and 1.06 in P2-B, and would lose the separate audit trail and the quick disable switch. I add the key before the second user's data lands.
- **REST API instead of HTTP API.** 3.50 per million against 1.00. At this volume the difference is a few cents, so I chose HTTP API for the lower price and the simpler feature set.
- **Provisioned DynamoDB at list price.** Higher than on-demand at this load, and only free inside the free tier.
- **Run everything on one small always-on server.** Not priced. I rejected it earlier for operations reasons, not for cost.
