# Oura Lab brand package

The brand identity and design system for Oura Lab, in its Direction 3 form (Story feed): a chart-only, read-only app for Oura ring data. It ships as native Android (Jetpack Compose, Canvas charts, minSdk 33) first and as an iPhone PWA second. The target device is the Galaxy Z Fold8 (cover and inner screen), plus conventional phones.

Every chart, number and mock in this folder uses **synthetic data** generated from a fixed seed in `tools/synthetic.py`. No real health data is used anywhere.

The mocks, chart sheets, layout sheet and motion demo come from the earlier Washi tray direction. They are kept as a record, are marked superseded in `DESIGN.md`, and are not regenerated. The palette, tokens, type specimen, fonts and Android color resources are Direction 3.

Start with `DESIGN.md` (the system) and `RESEARCH.md` (why). `SOURCES.md` lists every external reference.

## Documents
| File | What it is |
|---|---|
| `README.md` | This file: every file and how to reuse it. |
| `RESEARCH.md` | The five styles, how they combine, conflicts resolved, Fold8 facts, and the contrast with Mickey's research. |
| `DESIGN.md` | The Direction 3 system: brand, color, type, space, cards and navigation, the vertical feed, Fold8, chart adaptation, chart and component language, motion, app icon, risks. |
| `SOURCES.md` | URLs used, fonts and licenses, tools. |

## Mark (`mark/`)
| File | Use |
|---|---|
| `concepts/A_enso_signal.svg`, `B_ripple_stone.svg`, `C_raked_stone.svg` | Record of the three concepts. A is the mark. B and C are not. |
| `concepts_contact_sheet.png` / `.html` | The concepts at 16 to 512 px, light and dark, with notes. |
| `oura-lab-mark-color-light.svg`, `-color-dark.svg` | Full mark for 32 px and up. |
| `oura-lab-mark-small-color-light.svg`, `-small-color-dark.svg`, `-small-mono.svg` | Small variant for 16 to 24 px (favicon, status bar). |
| `oura-lab-mark-mono.svg` | One color via `currentColor`. |
| `oura-lab-mark-mono-ink.svg`, `-mono-washi.svg` | Fixed ink or washi single color. |
| `oura-lab-wordmark-light.svg`, `-dark.svg` | "Oura Lab" outlined from Shippori Mincho Medium (no font needed). Unchanged by Direction 3. |
| `oura-lab-lockup-horizontal-{light,dark}.svg`, `oura-lab-lockup-stacked-{light,dark}.svg` | Mark plus wordmark. |

## Color (`palette/`)
| File | Use |
|---|---|
| `palette.png` / `.html` | Swatches, light and dark, with roles and contrast on the tile surface. |
| `contrast_report.md` | WCAG contrast for text, graphics, glass worst cases and color-vision-deficiency pairs. |
| `contrast.json` | The same data, machine-readable. Sheets read the palette from here. |

## Tokens (`tokens/`)
| File | Use |
|---|---|
| `design-tokens.json` | W3C Design Tokens (format 2025.10): color, type, space, radius, elevation, stroke, layout, size classes, glass, motion. |
| `tokens.css` | CSS custom properties for the PWA. Supports `data-theme="dark"`, `prefers-color-scheme`, size-class media queries at 600 and 840, and `prefers-reduced-motion`. |
| `OuraLabTokens.kt` | Compose tokens: `OuraLabPalette` for light and dark, fonts, the size class enum, `OuraLabType` per class, space, radius, stroke, stones, chart sizes, elevation and `OuraLabMotion`. The module copy is written by `tools/build_tokens.py`, together with `values/colors.xml` and `values-night/colors.xml`. |

## Type (`type/`, `fonts/`)
| File | Use |
|---|---|
| `type/type_scale.png` / `.html` | Specimen of every role with sizes for compact, medium and expanded. |
| `fonts/Fraunces-{Medium,SemiBold}-latin.ttf` | Serif for titles, static instances (SOFT 50) cut from the official variable font. |
| `fonts/DMSans-{Regular,Medium,SemiBold,Bold,Italic}-latin.ttf` | Sans for labels, numbers and body, static instances. |
| `fonts/OFL-Fraunces.txt`, `OFL-DMSans.txt` | SIL Open Font License texts; ship them with the app. |
| `fonts/ShipporiMincho-Medium-latin.ttf`, `OFL-ShipporiMincho.txt` | Source of the outlined wordmark only. Not packaged in the app. |

## Layout (`layout/`)
| File | Use |
|---|---|
| `bento_grid.png` / `.html` | Size classes table, footprints of every mock screen with columns, margins, hinge and glass nav, plus how charts adapt. |

## Charts (`charts/`)
| File | Use |
|---|---|
| `chart_language.png` / `.html` | Line and sparkline, bars, range with interval, nightly estimate, stacked sleep stages, heart rate 48 h, early signal, and empty states, light and dark. |

## Motion (`motion/`)
| File | Use |
|---|---|
| `motion_demo.html` | Working demo of Rake, Stone placement, Ripple, Ink bloom, Mist and the fold reflow. It reads `../tokens/tokens.css` and has reduced-motion and dark switches. Open it in a browser straight from disk. |

## Icons (`icons/`)
| File | Use |
|---|---|
| `android/ic_launcher.xml` | Adaptive icon definition for `res/mipmap-anydpi-v26`. |
| `android/ic_launcher_{background,foreground}_{light,dark}.{svg,xml}` | Layers as SVG and as VectorDrawable XML (108 dp). Light is the default. |
| `android/ic_launcher_monochrome.{svg,xml}` | Monochrome layer for Android 13+ themed icons. |
| `png/android_*_432.png` | 432 px PNG of each layer. |
| `pwa/icon-{192,512}-{light,dark}.png`, `pwa/icon-any-{light,dark}.svg` | PWA icons, purpose "any". |
| `pwa/icon-maskable-{192,512}-{light,dark}.png`, `pwa/icon-maskable-{light,dark}.svg` | PWA maskable icons (mark inside the 80% safe circle). |
| `pwa/apple-touch-icon-180-{light,dark}.png`, `pwa/apple-touch-icon-{light,dark}.svg` | iPhone home screen icon. |
| `pwa/favicon.svg` | Small mark; switches colors with `prefers-color-scheme`. |
| `pwa/manifest.webmanifest.example.json` | Example manifest wiring the icons. |
| `icon_previews.png` / `.html` | Launcher masks, layers with the safe circle, themed icon, PWA icons, favicon sizes, light and dark. |

## Mocks (`mocks/`, superseded Washi direction)
Synthetic data only. Each screen has "synthetic data · datos sintéticos" in its footer.

| File | Size |
|---|---|
| `png/01_phone_brief_{light,dark}.png` | conventional phone, 360 x 780 dp at 3x (1080 x 2340 px) |
| `png/02_phone_detail_{light,dark}.png` | phone, chart detail |
| `png/03_phone_early_{light,dark}.png` | phone, calibrating and early signal |
| `png/04_fold_cover_{light,dark}.png` | Fold8 cover, 475 x 751 dp at 3x |
| `png/05_fold_inner_portrait_A_{light,dark}.png` | chosen inner portrait A, tray over canvas, 704 x 933 dp at 2x |
| `png/07_fold_inner_landscape_A_{light,dark}.png` | chosen inner landscape A, list and detail on the crease, 933 x 704 dp at 2x |
| `alternatives/png/06_fold_inner_portrait_B_{light,dark}.png` | rejected inner portrait B |
| `alternatives/png/08_fold_inner_landscape_B_{light,dark}.png` | rejected inner landscape B |
| `mocks_sheet_phone_{light,dark}.png` | the three phone screens side by side |
| `mocks_sheet_fold_{light,dark}.png` | cover and the four inner compositions, with the hinge drawn as a dashed overlay |
| `src/*.html` | the HTML source of each screen (open it to inspect sizes) |

## Tools (`tools/`)
Python 3 scripts. The drift check uses the repository dev group (`fonttools`, `uharfbuzz`). A full PNG rebuild also needs `numpy`, `pillow`, and headless Chrome, which is not part of CI. `scripts/check_design_drift.py` regenerates tokens, contrast, marks, and icon SVG or XML, then fails if those files differ from the commit. It does not render pixels. `tools/build_all.sh` rebuilds the sheets and mocks when Chrome is available. It does not write a `_qa/` folder into this repository.

| Script | Writes |
|---|---|
| `palette.py` | `palette/contrast.json`, `palette/contrast_report.md` (the single source of the palette) |
| `build_tokens.py` | `tokens/design-tokens.json`, `tokens.css`, `OuraLabTokens.kt` |
| `build_marks.py` | all `mark/*.svg` (geometry on a 64 grid; wordmark outlined with HarfBuzz and fontTools) |
| `build_concept_sheet.py` | `mark/concepts_contact_sheet.*` |
| `charts.py` | SVG chart library used by the sheets and mocks |
| `synthetic.py` | seeded synthetic series (seed 20261201) |
| `build_chart_sheet.py` | `charts/chart_language.*` |
| `build_mocks.py` | `mocks/src`, `mocks/png`, mock sheets (`python3 tools/build_mocks.py 05_fold_inner_portrait_A` renders one screen) |
| `build_layout.py` | `layout/bento_grid.*` (reads tile footprints from the mocks) |
| `build_icons.py`, `build_icon_preview.py` | `icons/*` |
| `build_specimens.py` | `type/type_scale.*`, `palette/palette.*` |
| `scripts/check_design_drift.py` | Compares regenerated tokens, marks, and icon vectors with the commit. |
| `render.py` | HTML or SVG to PNG through headless Chrome, then cleaned |
| `clean_png.py` | Rewrites PNGs to keep only IHDR, pHYs, IDAT and IEND; `--check` lists chunks |
| `sheet_common.py` | shared font faces and palette loader |

## Reuse
- **Android:**
  - Copy `tokens/OuraLabTokens.kt`, the fonts (renamed to lowercase with underscores for `res/font`), and the `icons/android` XML files.
  - Charts follow `DESIGN.md` sections 8 and 9.
  - Draw them with Canvas, using the stroke and color tokens.
- **PWA:**
  - Link `tokens/tokens.css`, serve the fonts with the `@font-face` rules from `tools/sheet_common.py`, and use the `icons/pwa` files and the example manifest.
- **Changing a color or size:**
  - Edit `tools/palette.py` or `tools/build_tokens.py`, then run `tools/build_all.sh`.
