# Android shell

The app is a read-only brief tray. It draws no charts and it opens no network connection.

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

One screen, the brief. Compact, medium, and expanded follow the size classes in the generated tokens. The Fold8 cover (about 475 dp) uses the compact tray without the note cell. Quiet days show the raked empty state. A block with `early` shows the words "Early signal". Tile bodies are empty frames.
