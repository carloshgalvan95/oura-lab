# Sources

All links were opened on 2026-12-01 (UTC-6). Nothing below is quoted verbatim; the documents paraphrase.

## Base research
- Direction "Washi tray, one stone, a little glass", approved before this package. The research note stays outside this repository.

## Styles
- Japandi: https://www.architecturaldigest.com/story/japandi-style-101
- Japanese dry garden: https://najga.org/the-dry-landscape-garden/
- Ryoanji rock garden: https://www.japan-guide.com/e/e2097.html
- Japanese rock garden overview: https://en.wikipedia.org/wiki/Japanese_rock_garden
- Ma (negative space): https://en.wikipedia.org/wiki/Ma_(negative_space)
- Bento grid layout: https://www.setproduct.com/blog/bento-grid-layout-design-guide
- Glassmorphism, legibility risks: https://www.nngroup.com/articles/glassmorphism/
- Apple HIG, materials (glass on the functional layer): https://developer.apple.com/design/human-interface-guidelines/materials
- Modular scale: https://alistapart.com/article/more-meaningful-typography/ and https://www.modularscale.com/

## Android, Fold8 and Compose
- Window size classes: https://developer.android.com/develop/adaptive-apps/guides/use-window-size-classes
- Fold-aware apps, postures, FoldingFeature: https://developer.android.com/develop/adaptive-apps/guides/foldables/make-your-app-fold-aware
- Canonical layouts: https://developer.android.com/develop/adaptive-apps/guides/canonical-layouts
- List-detail layout: https://developer.android.com/develop/ui/compose/layouts/adaptive/list-detail
- State saving across configuration changes: https://developer.android.com/develop/ui/compose/state-saving
- Lazy item animations (animateItem): https://developer.android.com/develop/ui/compose/lists#item-animations
- Customizing animations (tween, spring): https://developer.android.com/develop/ui/compose/animation/customize
- ANIMATOR_DURATION_SCALE: https://developer.android.com/reference/android/provider/Settings.Global#ANIMATOR_DURATION_SCALE
- Blur in Compose (Modifier.blur blurs the element itself): https://developer.android.com/develop/ui/compose/graphics/blur/overview
- Haze, backdrop blur for Compose (Apache 2.0): https://github.com/chrisbanes/haze
- Adaptive icons: https://developer.android.com/develop/ui/views/launch/icon_design_adaptive
- Galaxy Z Fold8 window metrics (cover 475 x 751 dp, inner 704 x 933 / 933 x 704 dp, fold at 466): https://windowinsets.info/galaxy-z-fold8

## Web and PWA
- prefers-reduced-motion: https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion
- CSS linear() easing (spring approximation): https://developer.mozilla.org/en-US/docs/Web/CSS/easing-function/linear
- Maskable icons: https://web.dev/articles/maskable-icon

## Tokens, motion, color
- W3C Design Tokens format 2025.10: https://www.designtokens.org/tr/2025.10/format/
- Material 3 easing and duration tokens (emphasized decelerate 0.05, 0.7, 0.1, 1): https://m3.material.io/styles/motion/easing-and-duration/tokens-specs
- WCAG 2.2: https://www.w3.org/TR/WCAG22/
- Contrast minimum: https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- Non-text contrast: https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html
- Color vision deficiency simulation, Machado, Oliveira and Fernandes 2009: https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html
- Showing uncertainty in charts: https://service-manual.ons.gov.uk/data-visualisation/guidance/showing-uncertainty-in-charts

## Fonts (downloaded from the official Google Fonts repository; license allows redistribution)
- Shippori Mincho (wordmark outline source only), by FONTDASU, SIL OFL 1.1: https://github.com/google/fonts/tree/main/ofl/shipporimincho (specimen https://fonts.google.com/specimen/Shippori+Mincho)
- Fraunces, by Undercase Type, SIL OFL 1.1: https://github.com/google/fonts/tree/main/ofl/fraunces
- DM Sans, by Colophon Foundry and Jonny Pinhorn, SIL OFL 1.1: https://github.com/google/fonts/tree/main/ofl/dmsans
- OFL FAQ: https://openfontlicense.org/ofl-faq/

## Tools (free, open source)
- HarfBuzz Python bindings (uharfbuzz) and fontTools, used for outlining the wordmark and subsetting fonts.
- Google Chrome headless, used for rendering HTML and SVG to PNG.
- `tools/clean_png.py` (this package) strips PNG metadata.
