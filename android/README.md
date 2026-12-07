# Android shell

The app is a read-only brief tray. It draws the six chart blocks inside the existing tiles. Every tile opens a detail. Scatter shows the weekly slope and readings. Stacked shows each band on its own. Forest groups rows by outcome. The lag map is a strip on the phone and a matrix on inner portrait. It opens no network connection.

## Build

From `android/`:

```
./gradlew :app:assembleDebug :app:testDebugUnitTest :app:verifyRoborazziDebug
```

Java 21 and an Android SDK are required. `compileSdk` is 37.2. `targetSdk` is 37. `minSdk` is 33. `applicationId` is `lab.oura.app`. Do not commit `local.properties`, a keystore, or a signing config.

`recordRoborazziDebug` rewrites the goldens under `app/src/test/snapshots/`. Record only when the layout change is intentional, then run verify twice.

## What the module uses

- Tokens come from `design/tokens/design-tokens.json`. `design/tools/build_tokens.py` writes `app/src/main/java/lab/oura/design/OuraLabTokens.kt`. Do not edit that file by hand.
- Fonts are copied at build time from `design/fonts/`. The SIL OFL texts are packaged as assets. The font files are not copied into git a second time.
- Snapshot fixtures are the JSON files in `tests/fixtures/api/`, read as assets. The app does not cache them. The Kotlin package is `lab.oura.app.snapshot`. A directory named `data` is ignored everywhere in this repository, so the sources are not stored under that name.
- Unknown JSON keys are ignored. A block whose type is not one of the six chart types is skipped.
- Text in the app is English. The design mocks are Spanish specimens and are not the strings this app shows.

## Screens

One screen, the brief. Tile positions are the footprints in the mock HTML, checked by `TrayBoundsTest`.

- Phone artboard, also used on the 393 dp frame: kicker, title, a 320 by 320 hero, a 152 tile, and the note. The 393 frame does not stretch those tiles. Early signal uses the three tiles from mock 03.
- Fold8 cover, 475: kicker, title, a 434 by 209 hero, and two 209 tiles. No note.
- Inner portrait A, 704: kicker, title, a 656 by 302 hero, a 48 dp crease gap, four 152 tiles, then 320 by 152 tiles. A slot with no block is left out.
- Inner landscape A, 933: left pane is the title, a 418 by 201 hero, and two 201 tiles. A 48 dp gap sits on the hinge. The right pane is a column for the selected tile. It starts on the hero. Tapping a line or columns tile swaps the pane. Back returns to the hero. Tapping the selected tile does nothing.
- Status and the glass tab bar are not drawn. Their vertical space stays empty.
- Quiet days keep the kicker and the title, and draw the raked empty state in the hero footprint.
- A `line` block draws in the hero and in the landscape detail pane. A `columns` block draws in the tile the tray already gives it. A 1x1 columns tile shows the last 7 nights in three rows: the last value at the numeral token that fits, the caption "Last night" when the body can hold it, and the columns. A short body drops the caption first, then steps the value down to the next numeral token, and keeps a column band. Wider columns tiles keep the axis and the value band, and show 14 nights. The detail pane can show up to 90.
- A `scatter` block draws nightly points, a moss trend through the mean of those points, and a faint band between `slope_low` and `slope_high`. The slope number is left off a 1x1 tile. A 2x1 `stacked` tile draws the last 7 present nights as wide columns. A null is a gap, not a zero. Direct labels sit at the right, and "last night" sits under the last column. A wider detail pane keeps more nights only while each column stays at least 10 dp. The contract has no total, so the header does not invent one. A `bars` block draws one row per exposure: an ink interval, a moss dot, and "less" and "more" at the ends. n below 5 is hollow and dashed. A `heatmap` block draws the lag map: one stone per cell, round moss for together and a flat clay stone for opposite. p and q are not drawn.
- Chart marks come from `lab.oura.app.chart`: a 7-night mean, `ticksFor` (2, 3, 5, or 7 by width), weekend flags, and label de-overlap. The tests assert those values directly. They do not compare pixels.
- A 1x1 line is a sparkline. Early signal (the flag, or n below 14) uses a dashed moss line, a hatch, the chip "early signal", and a pebble row. n below 5 draws hollow dashed marks. n of 0 draws the raked empty state and no axes.
- The line block has no base band in v1, so the chart does not invent one. The hero detail is the exception: it draws the hold band from `docs/chart_spec.md` (-0.5 to 0.75) and counts nights in those fixed zones.
- Phone, cover, and inner portrait push a full-screen detail. The range pill is `1 wk` and `1 mo`. `3 mo` is shown when the block has 60 days or more. The hero detail draws the hold band and the smoothed line when the snapshot carries them, and adds "Nights by zone" and "Nights". A line detail adds "Nights" and, with at least 5 nights, "Where last night sits". A base band is drawn when the snapshot carries one. A columns detail draws signed minutes around a zero line and, on the full window, "Running total" and "By weekday". A scatter detail draws the trend through the anchor when the snapshot carries one, and adds the weekly slope and readings. A stacked detail adds each band on its own, uses the series label and ramp order when the snapshot carries them, and adds "Range share", one horizontal bar with the band label and percent on each segment, when total has at least 5 nights. A forest detail prints the interval level from the snapshot and omits it when the level is absent. A lag detail uses snapshot labels and the window length when they are present, and otherwise the local names. A non-hero detail takes the title, unit, and caption from the block when they are present. The hero detail keeps the verdict as its title and does not show a caption that only repeats n. A stale snapshot with a timestamp says "updated N h ago". Running total shows the last cumulative value in signed minutes. A tap on a lag well reads that cell: the lag word, together or opposite, rho, and n. The screen opens with no callout. A tap snaps to a night and draws one dense-glass line in the 32 dp lane. The glass is Haze (`dev.chrisbanes.haze` 2.2.0). JVM goldens show the callout chrome without the blur. Phone, cover, and inner portrait open by clipping from the tapped tile, radius `radius.tile` to 0, over 500 ms, and close with bloom close (320 ms). The back gesture scales the detail to 0.9 over the scrim. The landscape pane does not bloom. It mists out in 150 ms and the next detail mists in over 350 ms with a `space.xs` rise. Tiles above 1x1 show the "early signal" header chip, and the chart does not repeat it. A 1x1 cell keeps the hatch and the pebbles and does not show that chip.

To add a chart type, extend `ChartBody` with a layout function that returns marks and a Canvas that paints those marks from the tokens. Keep the tile footprints in `BriefGeometry` unchanged.
