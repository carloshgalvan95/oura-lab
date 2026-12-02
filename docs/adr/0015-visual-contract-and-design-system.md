# 0015. Visual contract and design system

- Status: Proposed
- Date: 2026-12-02

## Context

Phase 7 is a read-only, chart-only app: native Android first, then an iPhone PWA. The finished screens have to match one design, not a loose interpretation of it. The design lives in `design/`. Its numbers and pictures are synthetic, seed 20261201. No health data, host path, or box path belongs in that tree.

The mark is the enso (concept A). The designer recommended the raked stone (concept C). I chose A. B and C stay under `design/mark/concepts/` as a record. The type pair is Shippori Mincho and Schibsted Grotesk. Newsreader with Hanken Grotesk is rejected. Light and dark are both required. Glass is only on the floating layer. minSdk is 33, with no blur fallback. The app is for two people and is not distributed, so there is no screen-reader or TalkBack work. The Fold8 wide cover is about 475 by 751 dp. The inner screen is 4:3. Inner portrait A and inner landscape A are the chosen compositions. B is only under `design/mocks/alternatives/`.

## Decision

`design/tokens/design-tokens.json` is the single source for color, type, space, radius, and stroke. `tokens.css` and `OuraLabTokens.kt` are generated from it by `design/tools/build_tokens.py`. I do not hand-edit those outputs. `scripts/check_design_drift.py` regenerates the tokens, the contrast report, the mark SVGs, and the icon SVG and XML, and it fails if they differ from the commit. It does not launch Chrome.

`design/MANIFEST.sha256` lists SHA-256 hashes for the mocks, marks, icons, fonts, and the generated Compose token file. A visual change shows up as a hash change in the diff. The test suite checks that the manifest matches the files, that token outputs agree with `design-tokens.json`, that ink text on a tile stays at or above 4.5:1, and that graphics marked `pass-3:1` stay at or above 3:1.

Later Android and PWA work, which this record does not build, follows these rules:

- Screenshot tests cover every screen, both themes, and each size class: phone, Fold8 cover, Fold8 inner portrait, and Fold8 inner landscape.
- A pixel diff may change at most 0.2 percent of pixels, and a stroke may not move by more than 2 dp. That tolerance is the proposed bar.
- App code takes color and type from generated tokens. A hand-typed color in the app is a defect. The generator may stay the Python script here, or move to Style Dictionary later, as long as `design-tokens.json` remains the source.
- A screen does not ship without its golden.
- A visual change is a pull request that updates the tokens or the mocks, updates the manifest, and passes the drift check. I review that diff before it merges.

## Consequences

- The repository can reject a silent edit to a token or a mock.
- Pixel-exact screens are not guaranteed yet. The hashes lock the current pictures. They do not compare an app screenshot to those pictures. That comparison starts when the golden screenshot tests exist.
- Chrome stays a local tool for redrawing PNG sheets and mocks. CI does not need it.
- The daily brief, the validator, and the phase 3 gate do not change.

## Risks

- The enso can be read as a ring. I accept that for this personal app.
- CI will not notice a generator change that only affects PNG pixels, until someone regenerates the pictures and the manifest test fails or is updated.
- The mock pictures still use the Spanish specimen sentences they were drawn with. The product brief stays English.
- Shippori Mincho in this tree is a Latin subset. A missing glyph needs a new subset, not a hand edit of a PNG.
- minSdk 33 means an older phone has no blur. There is no fallback, by decision.

## Rollback

Delete `design/` and this ADR, and remove the design lines from the README, the agent guide, and the project rule. The brief and the validator stay. No app code has to be reverted, because none is added here.

## Alternatives considered

- Keep the design only as pictures, with no token file. I rejected this. A picture cannot tell the app which hex to use.
- Treat concept C as the mark because it was the recommendation. I rejected this. The mark is A.
- Run headless Chrome in CI on every push. I rejected this for now. The drift check covers the vectors. Pixel renders stay local.

## Open questions

- Confirm the 0.2 percent and 2 dp tolerance on the first device capture. Until then it is the proposed bar, not a measured one.
- Decide whether a later toolchain replaces the Python generator with Style Dictionary. The source file does not change either way.
- Decide when to redraw the mock sentences in English. The current pixels keep the specimen wording.
