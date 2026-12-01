# 0013. Phase 7 privacy boundary and multi-user

- Status: Proposed
- Date: 2026-12-01

## Context

Phase 7 puts health data from more than one person into a cloud account I operate. [ADR 0001](0001-public-repo-and-privacy-boundary.md) set the boundary for a single person and a public repository. This ADR extends it to several users, to devices, and to the cloud. The second user is a person who trusts me and who has her own ring. Her data is hers.

I read the [Oura API and MCP Agreement](https://cloud.ouraring.com/legal/api-agreement) on 2026-12-01. It states an effective date of June 8, 2026. I am not a lawyer and this is not legal advice. These are the clauses that bear on the design, by the section numbers on that page. I keep them here as facts, and I accept the risk they carry (see Decision):

- **Derived data counts.** "User Data" includes data derived from or based on the data from the API (section 1). A snapshot or an aggregate is User Data too.
- **AI use (4(d), 4(a)(iii), 4(a)(iv)).** Anyone using an LLM with this data may, unless an Aggregator, access it solely through Oura's MCP Server. The text says not to use the Oura API to "prompt, or otherwise provide input or data to any AI Model or AI Platform." Training, fine-tuning, and persistent representations are prohibited. It is not clear whether an aggregate computed from API data may go to an LLM.
- **Retention (3(m), 4(a)(x)).** API data "may not be stored or retained beyond the duration strictly necessary." Data from the MCP Server may not be stored or cached. It is not clear how a long personal history warehouse fits this wording.
- **User rights (5(f)).** A user may opt out, revoke consent, and delete her data at any time. I must stop processing at once on opt-out and delete all of that user's data within 72 hours of a request. I may not retain any of it afterward.
- **Security (section 9).** Role-based access and multi-factor authentication, encryption in transit and at rest, network security controls including firewalls and intrusion detection (9(a)), a Data Incident notice to Oura within 24 hours of discovery (9(b)), and an audit right for Oura (9(h)).
- **Credentials (3(i)).** A client secret may not be shared or used for more than one application or service.
- **Other.** No charging users (4(a)(xiii)). No press release or announcement that references Oura without prior written consent (4(f)). Oura marks are not mine to use without permission, and the product name contains one.

Oura's own consent screen already asks each user to approve each data type ([API v2 docs](https://cloud.ouraring.com/v2/docs)). My app adds a consent step before that.

The app is for personal use by me and one other person who has her own ring. I do not intend to sell it or charge for it, at any time, and I do not plan to offer it beyond people close to me.

## Decision

**Accepted risk (my decision).** I accept the risk that comes with the agreement clauses above, for personal use by me and by the second person, who uses it with her own ring and her own consent. This is a decision I take as the owner of the project, with the facts in front of me. It is not a legal opinion. Specifically:

- I will not send any message to Oura about this. No questions, no approval request, and no waiting for an answer. Nothing in the project depends on a reply from Oura.
- The cloud pipeline has **no LLM in v1 by default.** The deterministic engine stays ([ADR 0006](0006-brief-inference.md)). If I later want an LLM over aggregates, that is a separate risk decision that I take on its own, in its own ADR, with the agreement text in front of me. It is not part of this ADR and I take no such decision here.
- Retention stays a per-user setting with a documented default, so I can shorten it later without a redesign.
- The app is never sold and never charges. A public announcement about the app that references Oura, a change to the product name, any wider audience, any sale, or any commercial use means I re-read the agreement first, before I do it, and I record what I decide. This is a trigger to re-read, not a request to Oura.

The following stay **design requirements**, whatever risk I accept: per-user isolation, consent, the 72 hour deletion target, encryption in transit and at rest, least privilege, and the incident runbook.

**Data classes and where each may live.**

| Class | Cloud | Device | Public repo |
| --- | --- | --- | --- |
| Raw Oura data (warehouse) | Yes, one prefix per user | Never | Never |
| Derived snapshots (chart-ready aggregates) | Yes | Latest snapshot only, in app-private storage | Synthetic only |
| Oura tokens and client secret | Secrets Manager only | Never | Never |
| Account data (email, user id) | Cognito | Session tokens only | Never |
| Logs and metrics | CloudWatch, no health values, no tokens | None | Never |

**On device.** Only the latest snapshot and the app session. Android uses app-private storage, Keystore-backed secure storage for session tokens, and no cloud backup of app data. The PWA caches the snapshot and nothing else, runs under a strict CSP, loads no third-party script, and has no analytics. Sign-out and disconnect clear the cache. No client ever holds an Oura token or the Oura secret.

**Consent.**

- Before the Oura authorize link, the app shows a consent screen with a version. It states what is read and for which scopes, who can see it, how long it is kept, how to disconnect, how to delete, and that nothing is shared, sold, advertised against, or used to train a model.
- I request only the scopes the shipped charts need. The `email` scope is not requested.
- A consent record (user id, consent text version, scopes, timestamp) is stored in DynamoDB. A new text version asks again.
- I am honest on the screen about the operator. As the person who runs the account, I could technically read the data in AWS. I will not, except for support that the user asks for. Production data access goes through a break-glass role with MFA and an audit trail.

**Per-user isolation.**

- The user is always the verified `sub` from the token. A user id in a path, query, or body is ignored.
- S3 keys, DynamoDB keys, and secret names all derive from `sub`.
- CI runs cross-user tests against synthetic users. A test with user A's token must fail to read user B's snapshot, and must fail to start user B's delete or connect.
- Roles have least privilege. The read handler cannot read token secrets.
- `dev` never holds real data or a real Oura credential.

**Disconnect and deletion.**

- *Disconnect* stops sync, deletes the user's token secret, and asks Oura to revoke the token if Oura offers that. I have not verified a revoke endpoint.
- *Delete my data* deletes every S3 object and version under the user prefix, the DynamoDB items for the user, the token secret with no recovery window, the Cognito user, and the device caches on the next sign-out. I will check the secret and key deletion windows in the AWS docs before I write the code.
- The target is minutes, automated. The hard limit is 72 hours, from the agreement.
- No backup of user data outlives a deletion. DynamoDB point-in-time recovery is off for user tables. S3 versions are deleted by the delete job, not by lifecycle alone.
- A user can also delete her Cognito account.

**Public repository.** Allowed: code, IaC without account ids, ARNs, pool ids, or domains (those live in private config), OpenAPI and schemas, ADRs, and synthetic fixtures. Not allowed: real data in any form, tokens, secrets, screenshots of real charts, sensitive habit labels, other people's information. CI keeps the checks from ADR 0001 and adds a check for account-id and ARN literals in IaC.

**LLM in the cloud: none in v1 by default.** The cloud pipeline stays deterministic ([ADR 0006](0006-brief-inference.md)). No data derived from the Oura API is sent to an LLM from the backend unless I take a separate, written risk decision later, as described under the accepted risk. The ADR 0001 rule that a model sees aggregates only stays the minimum bar for that future decision, and it is not enough on its own under the agreement text I read. Phase 6 is a separate decision.

**Incidents.** A runbook states the 24 hour notice to Oura, the stop-sync switch, secret rotation, and history rewrite for a leaked file ([ADR 0001](0001-public-repo-and-privacy-boundary.md)).

## Consequences

- I carry the agreement risk myself. Retention is a per-user configuration with a documented default, so a shorter window needs no redesign.
- Phase 1 holds only my own data. A second user joins only after the PWA exists and I have tested it ([ADR 0011](0011-phase-7-platform-and-api-contract.md)).
- A second user must pass the consent screen, and she can leave and delete in one step.
- The operator promise is a social commitment as well as an IAM one. I accept that.
- I will not use the data for anything except showing it to its owner. I will not train anything on it, share it, sell it, or combine it with other sources.
- Some agreement controls may not be met as written at this scale (see Risks). I accept that for personal use and still apply least privilege, encryption, and the runbook.
- I did not research privacy law that may apply, such as health data rules where each user lives. I will do that before the second user goes live.

## Risks

- A handler bug leaks across users. Cross-user tests, least privilege, and a two user scale reduce it. They do not remove it.
- Oura reads the agreement more strictly than I do on retention, derived data, or my use of a long history. Oura could suspend API access, which would stop sync for both users. I accepted that. The fallback is the single user local pipeline, or shortening retention.
- I may not meet the 9(a) list as written (for example intrusion detection) with a serverless design and no security services. I have not priced such services. I accept that for personal use. I still apply the controls that fit this scale, and I re-read the full list if the use ever widens.
- The agreement text changes. I re-read it when a trigger in the accepted risk block fires and record the date.
- A device is lost. The device holds only the latest snapshot and a session token that Cognito can revoke.
- A public post or the product name conflicts with Oura's branding or announcement terms (4(f)). That is why a public announcement triggers a re-read before it happens.

## Rollback

Disconnect and delete are the rollback for a user. For the project, I can switch the backend off, delete every user prefix, and return to the single user local pipeline. Consent records are kept only as long as the user exists.

## Alternatives considered

- **Keep all data on the phone.** Most private, but refresh tokens are single use, the analytics would have to be rewritten per platform, and a PWA on iPhone has limited storage.
- **Send aggregates to an LLM from the cloud now.** Not taken in this ADR. It is the riskiest clause for me, so it stays a later, separate decision.
- **Ask Oura for written clarification first.** Not taken. I decided to accept the risk for personal use instead of waiting on a reply.
- **Per-user AWS accounts or per-user KMS keys.** Stronger isolation. Rejected at two to ten users because of the fixed monthly cost per key and the operational weight. Revisit if the user count grows.
- **Operator cannot read data (client-side encryption).** Rejected for v1. The server must read the data to compute analytics.
