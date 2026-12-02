# Oura Lab brand research

Scope: visual identity for Oura Lab, a chart-only, read-only app for Oura ring data. Android native first (Jetpack Compose, charts drawn in Canvas, minSdk 33), then an iPhone PWA. Target device: Galaxy Z Fold8 (cover and inner screen), and conventional phones. Every chart in this package uses synthetic data.

Base: the approved direction "Washi tray, one stone, a little glass". This document keeps that direction, records what I changed and why, and adds the Fold8 compositions. Source URLs are in SOURCES.md. No quotes below are verbatim. All are paraphrases. The private research note stays outside this repository.

## 1. The five styles

### 1.1 Japandi
Japanese restraint plus Scandinavian warmth: natural materials, low saturation, few objects, handmade imperfection, function first ([Architectural Digest](https://www.architecturaldigest.com/story/japandi-style-101)).
What Oura Lab takes from it:
- A paper palette: warm off-white (washi) and warm charcoal (sumi), never pure white or pure black.
- Earth accents used rarely: moss, clay, indigo, ochre.
- Hairlines instead of boxes, matte surfaces, one accent per view.
- Asymmetry (fukinsei): the stone in the mark sits right of center, and the hero tile is never centered on its own.

### 1.2 Bento boxes
A tray of rectangular compartments of different sizes, each holding one thing, with one larger compartment as the anchor ([Setproduct bento guide](https://www.setproduct.com/blog/bento-grid-layout-design-guide)).
What Oura Lab takes from it:
- A square row unit (1x1 equals one column width) with 1x1, 2x1, 1x2, 2x2 and 3x2 hero, and full width tiles.
- One fact per tile and one hero per screen.
- 16 dp gutters and a 28 dp outer radius.

### 1.3 Glassmorphism
A translucent frosted layer with background blur, a thin light border and enough opacity to keep text legible. Its known failure is low contrast over busy content ([NN/g on glassmorphism](https://www.nngroup.com/articles/glassmorphism/)). Apple reserves its materials for the floating, functional layer rather than content ([Apple HIG, Materials](https://developer.apple.com/design/human-interface-guidelines/materials)).
What Oura Lab takes from it:
- Glass only on the floating layer: navigation pill, bottom sheet and chart callout.
- Tint from the paper color, never white or blue; 80% or 90% opacity, 24 dp blur, no shadow.

### 1.4 Modular type scale
Sizes derived from one base multiplied by a fixed ratio, so the steps relate to each other ([A List Apart, More Meaningful Typography](https://alistapart.com/article/more-meaningful-typography/), [modularscale.com](https://www.modularscale.com/)).
What Oura Lab takes from it:
- Two scales from one base. Text uses ratio 1.2 (minor third), so titles stay quiet. Numerals use ratio 1.333 (perfect fourth), so the number is the loudest thing on the tile.
- The base moves with the size class: 16, 17 and 18 sp.

### 1.5 Zen garden (karesansui) transitions
The dry garden: raked gravel, set stones and empty space, made to be looked at rather than walked through ([NAJGA, the dry landscape garden](https://najga.org/the-dry-landscape-garden/), [japan-guide, Ryoanji](https://www.japan-guide.com/e/e2097.html)).
What Oura Lab takes from it:
- Motion that rakes (lines drawn left to right), places (critically damped settle) and ripples (rings leaving a stone).
- No loops, no bounce, nothing moving without a cause.
- Ma (the meaningful interval, [Wikipedia, Ma](https://en.wikipedia.org/wiki/Ma_(negative_space))) as a measurable spacing token.

## 2. How the five combine

One sentence: **a matte washi tray (Japandi plus bento) of square compartments laid out on a modular scale, with a single sheet of milky glass floating above it and gravel that rakes into place when data arrives.**

| Layer | Style | Material | Token family |
|---|---|---|---|
| Canvas | Japandi, ma | paper ground with a 4 to 5% moss or clay wash | `color.ground`, `layout.screen-top-ma` |
| Tray | Bento | matte tiles, hairline border, radius 28 | `color.tile`, `radius.tile`, `layout.gutter` |
| Marks | Japandi ink | moss series, ink stone for today, hairline grid | `stroke.*`, `color.chart.*` |
| Words | Modular type | Shippori Mincho titles, Schibsted Grotesk labels and numbers | `type.*` |
| Floating layer | Glass | 80% or 90% washi or sumi tint, blur 24 | `glass.*` |
| Time | Zen garden | rake, stone, ripple, ink bloom, mist | `motion.*` |

## 3. Conflicts and how they are resolved

### 3.1 Glass vs matte
**Conflict.** Japandi is matte and natural; glass is glossy and synthetic. Glass behind chart text also costs contrast.

**Resolution.**
- Glass is rationed to the floating layer: nav pill, bottom sheet and the chart callout. Tiles, charts and chart text are always matte.
- Glass is milky and paper-tinted. It is closer to shoji paper than to a lens.
- Regular glass (80%) carries primary ink text only. Secondary text on glass needs dense glass (90%). This rule comes from the worst-case table in `palette/contrast_report.md`: ink-2 on 80% glass over an ink backdrop measures 4.12:1 (light) and 3.96:1 (dark), so it fails.
- minSdk 33, so real backdrop blur is available everywhere through RenderEffect (Haze library). There is no non-blur fallback path.

### 3.2 Dense bento vs ma
**Conflict.** A bento tray wants to be full; ma wants emptiness.

**Resolution.** Ma is a token, not leftover space:
- 48 dp above the first tile and between sections, 20 to 24 dp of padding inside each tile.
- One quiet cell per screen: a note, a quiet-day tile or an empty cell.
- At most 8 tiles on any screen.
- On the Fold8, the crease is always ma. Nothing is drawn across the hinge: either a gutter or a 48 dp pane gap sits on it.

### 3.3 Motion vs calm
**Conflict.** Animation competes with stillness.

**Resolution.**
- Motion happens only in response to the user or to data arriving. Nothing loops and nothing overshoots: springs are critically damped (damping 1.0).
- Exits are fast (150 ms) and entrances are slow (350 to 650 ms), like breath out and breath in.
- Reduced motion, from the system setting or `prefers-reduced-motion`: rake and ripple jump to their final frame, and everything else becomes a 120 ms fade with no movement.

### 3.4 Large bento radius vs Japandi crispness
**Resolution.** Tiles keep the 28 dp outer radius. Inside a tile everything is crisp: 8 dp inner radius, hairlines and square plot areas. Pill shapes appear only on the nav and the segmented control.

### 3.5 Texture vs chart honesty
**Resolution.** I dropped Mickey's paper grain (see section 5). The canvas keeps only two very low radial washes, moss 5% and clay 4%. That gives the floating glass something to blur without putting texture behind any chart mark.

### 3.6 Fold8 width vs stretching
**Conflict.** A phone layout stretched to 704 or 933 dp makes long lines and huge charts.

**Resolution.** The layout is designed per size class:
- Compact gets 2 columns, medium gets 4 columns, and expanded gets two panes of 2 columns split on the crease.
- Charts gain ticks and points as they grow, not thickness, and stroke widths stay constant.
- The type base grows by 1 sp per class.

## 4. Fold8 facts used (verified)
- **Window size classes** (Android docs): width compact < 600 dp, medium 600 to 839, expanded 840 to 1199. Height compact < 480, medium 480 to 899, expanded ≥ 900. [Android, window size classes](https://developer.android.com/develop/adaptive-apps/guides/use-window-size-classes).
- **Fold8 measurements** ([windowinsets.info, Galaxy Z Fold8](https://windowinsets.info/galaxy-z-fold8)):
  - Cover: about 475 x 751 dp, which is compact width.
  - Inner portrait: about 704 x 933 dp, medium width, with a horizontal fold at y about 466.
  - Inner landscape: about 933 x 704 dp, expanded width, with a vertical fold at x about 466.
  - The Fold8 Ultra has different numbers; see Risks in DESIGN.md.
- **Postures and continuity:** WindowManager reports a FoldingFeature with state and orientation. Tabletop is HALF_OPENED with a horizontal hinge; book is HALF_OPENED with a vertical hinge ([Android, make your app fold aware](https://developer.android.com/develop/adaptive-apps/guides/foldables/make-your-app-fold-aware)). State survives fold and unfold through ViewModel and rememberSaveable ([Android, state saving](https://developer.android.com/develop/ui/compose/state-saving)). The list-detail canonical layout fits the expanded pane split ([Android, list-detail](https://developer.android.com/develop/ui/compose/layouts/adaptive/list-detail)).

## 5. Contrast with Mickey's research

Mickey's direction is the base: the Washi and Sumi palette, bento metrics (gutter 16, radius 28, padding 20, inner radius 8, section gap 48, margins 20 and 24), the glass recipe, the five motion names, pebbles for n, hatched early signal, the raked quiet day, and the Fold reflow with list-detail.

| Topic | Mickey | This package | Why |
|---|---|---|---|
| ink-3 | #6F6A60 light, #8F897E dark | #625D55 light, #9A9488 dark | Mickey's values fail 4.5:1 on the tile surface. The new values pass on ground, tile and sunken (computed in `tools/palette.py`). |
| Semantic text | moss, clay, indigo used freely | clay and ochre text only at large sizes or as marks | Clay on tile is 4.30:1 and ochre on tile is 3.98:1, so they fail AA for body text. |
| Fonts | Newsreader + Hanken Grotesk | Shippori Mincho + Schibsted Grotesk | Decided. A Japanese mincho by FONTDASU with a Norwegian grotesk. Schibsted has tabular figures. Both are SIL OFL. Newsreader with Hanken Grotesk is rejected. |
| Text ratio | 1.25 | 1.2 for text, 1.333 for numerals | Titles at 1.25 got loud on the 704 dp inner screen. Making numerals the loudest step fits "the chart and the number lead". |
| Mark | Stone plus open arcs | Enso signal (concept A) | Decided. The designer recommended the raked stone (concept C). Carlos chose the enso. B and C stay in `mark/concepts/` as a record. |
| Today marker | not fixed | ink stone with a tile halo | Clay stays the brand stone. Today is ink, so a chart never needs an extra accent color. |
| Grain | 2 to 3% paper grain | none | Grain costs a full-screen bitmap draw and softens hairlines. The 4 to 5% washes give glass enough to blur. |
| Glass fallback | discussed | none | minSdk 33 means blur is always available, per Carlos. |
| Reduced motion | rake, ripple and bloom become a 120 ms fade; stone and mist are instant | rake and ripple jump to their final frame; the others become a 120 ms fade | A fade still tells the eye that something changed, and a final frame for decorative motion is calmer. |
| Mist drift | 8 dp | 4 dp | 8 dp reads as a slide on the cover screen. |
| Easing | standard | adds brush [0.55, 0, 0.25, 1] for line draw and an odd-number stagger (triads with a pause) | Brush gives the slow load and long glide of a brush stroke. Triads follow the odd-number grouping of stones. |
| Fold layouts | one proposal per posture | Cover, plus inner portrait A and inner landscape A | Decided. Fold8 wide cover is about 475 x 751 dp. The inner screen is 4:3. Composition B is rejected and kept under `mocks/alternatives/`. |
| Type styles | 6 named styles | 14 role tokens, but at most 6 sizes on any one screen | The roles exist so Compose and CSS can name intent; the visual rule "few sizes" still holds per screen. |
| Accessibility | some screen-reader notes | no screen-reader or hidden-table work | Decided. The app is for two people and is not distributed. Contrast on glass and reduced motion are kept. |

## 6. What I did not adopt
- **Purple or blue gradients, glowing data, emoji tiles, sparkles, default Inter.** All of these read as generic AI output.
- **The raked-stone mark (concept C) and the ripple stone (concept B) as the product mark.** Both stay in `mark/concepts/` only. The product mark is the enso.
- **Rainbow sleep stages.** The stages use a tonal ink ramp (deep ink, light stone, REM sand, awake as an outline).
