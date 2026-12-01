# 0011. Phase 7 platform: native Android first, PWA later, one contract

- Status: Proposed
- Date: 2026-12-01

## Context

Phase 7 turns Oura Lab into a product app. The app is new and separate from any other app I have built. Its job is to be my only touchpoint besides the Oura app, so the daily brief delivered through an assistant is not part of the end state. The Python pipeline on my own machine is a temporary bridge only.

Two kinds of people will use it. I use Android. A second person I want to share it with uses an iPhone and has her own ring. Both clients are read-only. They draw charts, never tables, and never show what the Oura app already shows ([ADR 0004](0004-brief-validator-and-private-rules.md), [ADR 0007](0007-chart-layer.md)).

For this kind of product the look is most of the value. I will iterate on the look and feel of the Android app for as long as it takes to reach a final look. Only then do I build the PWA, after I have used the app myself and before the second person uses it.

Facts that force the platform choice:

- Installing a native iPhone app on someone else's phone needs the paid Apple Developer Program, listed at 99 USD per year on [Apple's page](https://developer.apple.com/programs/) (read 2026-12-01). The free Personal Team signs only for my own devices and the build expires after 7 days, per the [Expo write-up](https://expo.dev/blog/apple-developer-program-explained-free-vs-paid) (read 2026-12-01). I do not want to pay for a developer account for this project.
- A PWA is a web app added to the home screen from Safari through Share, then Add to Home Screen, per [web.dev](https://web.dev/learn/pwa/installation) (read 2026-12-01). It needs no store and no developer account, and it updates when I deploy.
- Each user authorizes with her own Oura account and the backend holds the app secret and each user's tokens ([ADR 0012](0012-phase-7-aws-backend.md)). Neither client ever talks to the Oura API.

## Decision

I will ship two clients on one backend, in this order. **Native Android first. The PWA second, only after the look is final.**

1. **Native Android first.** Kotlin and Jetpack Compose. I draw the charts myself on the Compose canvas, so I control every pixel of the look. A chart library would limit styling, and the look is the point. I install it on my own phone as a signed release build. I do not need a store for that. I did not verify store fees or review rules, and they are not needed yet.
2. **Look freeze.** The look is final when I say so in writing. Until then the visual layer changes freely. After it, changes to the look are deliberate and versioned.
3. **PWA second.** TypeScript, installable, strict content security policy, no third-party scripts. It is built after the look freeze and after I have used the Android app myself. It reproduces the frozen look. The second person uses the PWA on her iPhone, and only after I have tested it myself and she has given consent ([ADR 0013](0013-phase-7-privacy-boundary-and-multi-user.md)). The PWA also runs on Android, so it is a fallback for any Android user.
4. **Contract first, in two layers.** Both layers live in this repository, and both are written before the second client exists.
   - *Data contract.* An OpenAPI 3.1 file plus JSON Schemas for the chart blocks. The path carries the major version (`/v1/...`) and each payload carries `schema_version`. Inside `v1`, changes are additive and clients ignore unknown keys, the same rule as in ADR 0007. The chart blocks are the six types already in the chart spec: `scatter`, `line`, `heatmap`, `bars`, `stacked`, `columns`. There is no table block, so a client cannot render one. This layer stays stable while the look changes.
   - *Visual contract.* A versioned design tokens file (colors, type scale, spacing, line weights, chart styles, light and dark) and a set of **golden screenshots** of every chart block rendered from synthetic fixtures. The Android app produces the goldens. Screenshot tests keep them honest. The PWA later renders the same fixtures and is compared against the same goldens. The goldens contain synthetic data only.
5. **Thin clients.** The server computes everything. A client receives chart-ready aggregates, draws them, and caches the latest snapshot. It does no health analytics, so both clients show the same numbers.
6. **Contract tests.** Android runs against the synthetic fixtures in CI from the start. The PWA joins the same fixtures when it exists. A change that breaks a fixture or a golden fails the build, unless I bump the visual contract on purpose.

## Consequences

- I get the best look on the platform I use every day, and I decide the look before I pay the cost of a second client.
- The second person waits for the PWA. Until then she has no app. I accept that.
- The data contract is proven against one client first. The risk is a contract shaped by Android habits. I limit it by writing the PWA's needs into the contract tests now, for example no field that only a canvas can use.
- Golden screenshots are the bridge between the clients. They cost a rendering test setup on Android. The PWA gets a free definition of done.
- A PWA on iPhone has limits: a manual install step and less control of storage and background behavior than a native app. The app is read-only with no push, so these limits matter little.
- Clients hold no Oura secret and no Oura token. What a client keeps on the device is defined in [ADR 0013](0013-phase-7-privacy-boundary-and-multi-user.md).
- I will not add a table, an app-score headline, a push notification, or a client-side model in v1.
- Hosting for the PWA (S3 and CloudFront) is deferred in [ADR 0012](0012-phase-7-aws-backend.md) and costed as a later increment in [ADR 0014](0014-phase-7-cost-model-and-guardrails.md).

## Risks

- The look never freezes and the PWA never starts. I set the freeze as an explicit decision, and the second person is waiting as a reminder.
- The PWA cannot match a hand-drawn Compose look on iPhone. The goldens will show the gap early. I can relax the match for a few details on purpose, and I record each one.
- Hand-drawn charts cost more work than a library, and I carry the bugs. Shared fixtures and golden tests limit this.
- Apple changes PWA behavior or install steps. The contract does not change, so only the iPhone client suffers.
- The data contract grows too fast and `v1` stops being stable. I gate every field with a synthetic fixture and a schema test before it ships.

## Rollback

Clients are disposable and the contract is the asset. If the hand-drawn charts become too costly, I can switch to a chart library without touching the backend or the contract. If the PWA is not good enough, I can enroll in the paid Apple program later and ship a native iPhone client against the same `v1` and the same goldens. If the second person never gets the PWA, nothing else breaks.

## Alternatives considered

- **PWA first (my earlier recommendation, option B).** Rejected by my own decision. The look is most of the value, and I want to refine it on native Android before building a second client.
- **PWA only (option A).** Rejected. It gives up the native look I want on my own phone.
- **Native iOS.** Rejected. It needs the paid account to reach another person's phone.
- **React Native or Flutter for both platforms.** Rejected for v1. It does not remove the iPhone distribution cost, and it adds a toolchain that competes with the hand-drawn Compose look.
- **A chart library on Android.** Kept as the rollback above. A library is faster and limits the look.
- **Clients that call the Oura API directly.** Rejected. Refresh tokens are single use, so a phone and a server would invalidate each other, and the app secret would have to ship in the client ([ADR 0012](0012-phase-7-aws-backend.md)).
