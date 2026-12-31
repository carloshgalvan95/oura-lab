# Android shell

The app is a read-only brief tray. It draws the six chart blocks inside the existing tiles. Every tile opens a detail. When the snapshot carries the optional `domains.sleep` block (ADR 0019), Today adds a Sleep tile beside Night vitals that follows the 7 day strip, Nights draws the 5 minute hypnogram of the chosen night, Highlights adds a Sleep filter, and the Sleep detail has a scrubbable hypnogram with a haptic tick, a stage bar, a duration trend, and a context card. When it carries `domains.night_vitals` (ADR 0020), Today adds one Night vitals tile that reads HRV, Night HR and temperature, Nights draws overnight HRV and heart rate curves under the hypnogram on the same time axis, Highlights adds a Heart & recovery filter, and the Night vitals detail has a metric pill bar, a 1 wk, 1 mo, 3 mo range, a scrubbable trend with the personal band from 14 nights, and a note that the lowest heart rate may differ slightly from the Oura app. When it carries `domains.activity` (ADR 0021), Today adds an Activity tile (steps with an intensity bar, the current day marked as in progress) and a Stress tile (stress and recovery minutes with Oura's day label, and Balance as a sub-metric) in one row after the vitals row, then a Top signal card, Nights shows the day before as a small context strip, Highlights adds Activity and Stress filters with weekday patterns, each with its n, and rest mode days shaded, and the Activity detail and the Stress detail have a 1 wk, 1 mo, 3 mo range and a scrubbable chart. The Activity detail adds the minutes by intensity, an energy-equivalent distance labelled as not distance walked, and the day in 5 minute steps when the snapshot carries it. The Stress detail says that Oura provides a daily summary, not an intraday stress curve. When it carries `domains.heart` (ADR 0022), Heart rate (daily awake range) and Workouts (week minutes with workout marks) sit under More metrics, collapsed on the phone and open in a pane, Nights may show the last relaxation session before the chosen night, Highlights adds a Workouts filter with labeled type bars, a separate intensity bar, and its n, and the Heart rate detail draws the awake range in indigo with a bpm axis and date labels, then the day curve on a full local day with an hour axis, a bpm axis, shaded workout segments and hatched session segments. Selecting a segment highlights it. The Workouts detail follows the 1 wk, 1 mo, 3 mo range: daily minutes for a week or a month, weekly totals for 3 months, labeled type bars, and a separate intensity bar. A missing part hides its card or filter. Recovery and Balance are the blocks with ids `fatigue` and `stress_balance`; no other block stands in for them. Scatter shows the weekly slope and readings. Stacked shows each band on its own. Forest groups rows by outcome. The lag map is a strip on the phone and a matrix on inner portrait. By default it reads bundled fixtures and opens no connection. A build with backend settings runs in live mode.

## Build

From `android/`:

```
./gradlew :app:assembleDebug :app:testDebugUnitTest :app:verifyRoborazziDebug
```

Java 21 and an Android SDK are required. `compileSdk` is 37.2. `targetSdk` is 37. `minSdk` is 33. `applicationId` is `lab.oura.app`. Do not commit `local.properties`, a keystore, or a signing config.

A signed release build for the owner's phone is cut from a `v*` tag by the `release` workflow. See [docs/release.md](../docs/release.md) for the keystore, the GitHub secrets and variables, the version scheme, and the install through Obtainium. The release variant has R8 off. `./gradlew :app:assembleRelease` without signing settings produces an unsigned APK, which is what the pull request workflow builds.

`recordRoborazziDebug` rewrites the goldens under `app/src/test/snapshots/`. Record only when the layout change is intentional, then run verify twice.

## Live mode

The same tray, fed by the Oura Lab API (`api/openapi.yaml`) instead of a fixture. It is read only and chart only.

A build is live only when all three of `OURA_LAB_API_BASE_URL`, `OURA_LAB_COGNITO_DOMAIN`, and `OURA_LAB_COGNITO_CLIENT_ID` are set. If any is blank the app is in fixture mode, which is the default and the mode every test and golden uses.

| Setting | Default | Meaning |
| --- | --- | --- |
| `OURA_LAB_API_BASE_URL` | empty | HTTPS base URL of the HTTP API, with no trailing path. |
| `OURA_LAB_COGNITO_DOMAIN` | empty | Hosted UI domain, `https://<prefix>.auth.<region>.amazoncognito.com`. |
| `OURA_LAB_COGNITO_CLIENT_ID` | empty | The public app client id (no secret). |
| `OURA_LAB_COGNITO_REDIRECT_URI` | `ouralab://auth/callback` | Must equal the `CognitoCallbackUri` stack parameter and a callback URL of the app client. |
| `OURA_LAB_OURA_RETURN_URI` | `ouralab://oauth/oura` | Must equal the `AppReturnUri` stack parameter. The API redirects here with `?status=ok` or `?status=error`. |

### Build a live debug APK

Put the values in `android/local.properties` (ignored by git), one `NAME=value` per line, or pass them with `-P`, or export them as environment variables. The first source found wins, in this order: `-P` or `gradle.properties`, then `local.properties`, then the environment.

```
# android/local.properties
sdk.dir=/path/to/Android/sdk
OURA_LAB_API_BASE_URL=https://<api-id>.execute-api.<region>.amazonaws.com
OURA_LAB_COGNITO_DOMAIN=https://<prefix>.auth.<region>.amazoncognito.com
OURA_LAB_COGNITO_CLIENT_ID=<app-client-id>
```

```
./gradlew :app:assembleDebug
# or, without a file:
./gradlew :app:assembleDebug \
  -POURA_LAB_API_BASE_URL=https://<api-id>.execute-api.<region>.amazonaws.com \
  -POURA_LAB_COGNITO_DOMAIN=https://<prefix>.auth.<region>.amazoncognito.com \
  -POURA_LAB_COGNITO_CLIENT_ID=<app-client-id>
```

Use the `dev` stack outputs for a `dev` build and the `prod` stack outputs for a `prod` build. Never commit `local.properties`, a keystore, a signing config, an endpoint, a pool id, or a client id. A custom redirect URI also changes the deep link filters, because the manifest takes its scheme, host, and path from the same settings. To go back to fixtures, remove the settings and rebuild.

### Flow

1. Not signed in: a sign-in screen with one button. It opens the Cognito hosted UI in a Custom Tab (plain `ACTION_VIEW` if no Custom Tab provider exists) with `response_type=code`, `scope=openid`, a PKCE `S256` challenge, and a random `state`. The verifier and state are kept encrypted until the callback, which expires after 10 minutes.
2. `ouralab://auth/callback` returns to `MainActivity` (`singleTask`). The app checks `state`, then posts the code and verifier to `/oauth2/token`. Access tokens refresh silently with the refresh token, and a rejected refresh ends the session.
3. Signed in with no snapshot (404) or no Oura link: a "Connect Oura" screen. The button calls `POST /v1/oura/connect` and opens the returned `authorize_url` in a Custom Tab. Oura redirects to the API callback, which redirects to `ouralab://oauth/oura`. The app then refreshes. The first brief appears after the next scheduled sync.
4. A snapshot is loaded: the same brief and detail screens. A discreet "Account" entry in the empty status band opens a sheet with Refresh, Connect or Reconnect Oura, Disconnect Oura, Sign out, and Delete my data (with a confirm step). The tray geometry does not change.

A 403 `no_consent` shows an explanation and no Connect button. The contract has no consent write endpoint yet, so an account without a consent record cannot go further from the app.

### Which Cognito token the API gets

The app sends the **access token** as `Authorization: Bearer <access_token>`.

The stack authorizer is an `HttpJwtAuthorizer` with `jwt_audience=[<app client id>]` and no route scopes (`infra/oura_lab_backend/stack.py`). API Gateway checks `aud`, and checks `client_id` only when `aud` is absent. A Cognito ID token carries `aud` equal to the client id. A Cognito access token has no `aud`, and carries `client_id` equal to the client id, so it passes the same check. Both carry `sub`, which is the only claim the handlers read (`backend/identity.py`).

The access token is the right bearer for an API. An ID token describes the signed-in user to the client, can hold profile claims, and is not meant for resource servers. The app also drops the ID token on arrival and never stores it. If a deployment ever needs the ID token, the change is one line in `OuraLabApi.send` plus keeping `id_token` in `AuthSession`.

### Storage and privacy

- The access token, refresh token, pending sign-in, and the cached snapshot are written to `noBackupFilesDir`, encrypted with AES-256-GCM. The key is created in the Android Keystore and never leaves it. Each file is bound to its purpose, so one cannot be read as another. A file that cannot be decrypted reads as absent and is removed.
- `allowBackup` is `false` and both backup rule files exclude every domain, so nothing reaches cloud backup or a device transfer.
- Sign out revokes the refresh token (best effort) and removes the tokens and the cached snapshot. Delete my data calls `DELETE /v1/me/data`, which also removes the Cognito account, so the session ends.
- The code never logs a token, a body, or an identifier. Value classes that hold secrets print no secret in `toString`.
- Cleartext HTTP is refused by the transport and by the platform.

### Offline and caching

`GET /v1/snapshot/latest` is sent with `If-None-Match` when a cached copy has an `ETag`, and a 304 reuses the cache. The deployed handler does not send an `ETag` yet (it sends `cache-control: no-store`), so today every load is a full 200. When the network or the server fails, the cached copy is drawn with `stale` set, so the detail says "updated N h ago" from `generated_at`, or from the time the copy was saved if the snapshot has none.

## What the module uses

- Tokens come from `design/tokens/design-tokens.json`. `design/tools/build_tokens.py` writes `app/src/main/java/lab/oura/design/OuraLabTokens.kt`. Do not edit that file by hand.
- Fonts are copied at build time from `design/fonts/`. The SIL OFL texts are packaged as assets. The font files are not copied into git a second time.
- Snapshot fixtures are the JSON files in `tests/fixtures/api/`, read as assets. Fixture mode does not cache them. The Kotlin packages are `lab.oura.app.snapshot` (models, fixture and live repositories, cache), `lab.oura.app.auth` (PKCE, Cognito client, token storage), `lab.oura.app.network` (HTTP transport and API client), and `lab.oura.app.live` (the live-mode controller and wiring). A directory named `data` is ignored everywhere in this repository, so the sources are not stored under that name.
- Unknown JSON keys are ignored. A block whose type is not one of the six chart types is skipped.
- Text in the app is English. The design mocks are Spanish specimens and are not the strings this app shows.

## Screens

One screen, the brief. Tile positions are the footprints in the mock HTML, checked by `TrayBoundsTest`.

- Phone artboard, also used on the 393 dp frame: kicker, title, a 320 by 320 hero, a 152 tile, and the note. The 393 frame does not stretch those tiles. Early signal uses the three tiles from mock 03.
- Fold8 cover, 475: kicker, title, a 434 by 209 hero, and two 209 tiles. No note.
- Inner portrait A, 704: kicker, title, a 656 by 302 hero, a 48 dp crease gap, four 152 tiles, then 320 by 152 tiles. A slot with no block is left out.
- Inner landscape A, 933: left pane is the title, a 418 by 201 hero, and two 201 tiles. A 48 dp gap sits on the hinge. The right pane is a column for the selected tile. It starts on the hero. Tapping a line or columns tile swaps the pane. Back returns to the hero. Tapping the selected tile does nothing. The pane width follows the window, so on a 841 dp unfolded window the pane and its content stay inside the right edge, and a short window shortens the pane. The back link in the pane names the previous pane screen (`‹ Today` for the hero) and is hidden when there is none. Back steps back through the panes.
- Status and the glass tab bar are not drawn. Their vertical space stays empty.
- Quiet days keep the kicker and the title, and draw the raked empty state in the hero footprint.
- A `line` block draws in the hero and in the landscape detail pane. A `columns` block draws in the tile the tray already gives it. A 1x1 columns tile shows the last 7 nights in three rows: the last value at the numeral token that fits, the caption "Last night" when the body can hold it, and the columns. A short body drops the caption first, then steps the value down to the next numeral token, and keeps a column band. Wider columns tiles keep the axis and the value band, and show 14 nights. The detail pane can show up to 90.
- A `scatter` block draws nightly points, a moss trend through the mean of those points, and a faint band between `slope_low` and `slope_high`. The slope number is left off a 1x1 tile. A 2x1 `stacked` tile draws the last 7 present nights as wide columns. A null is a gap, not a zero. Direct labels sit at the right, and "last night" sits under the last column. A wider detail pane keeps more nights only while each column stays at least 10 dp. The contract has no total, so the header does not invent one. A `bars` block draws one row per exposure: an ink interval, a moss dot, and "less" and "more" at the ends. n below 5 is hollow and dashed. A `heatmap` block draws the lag map: one stone per cell, round moss for together and a flat clay stone for opposite. p and q are not drawn.
- Chart marks come from `lab.oura.app.chart`: a 7-night mean, `ticksFor` (2, 3, 5, or 7 by width), weekend flags, and label de-overlap. The tests assert those values directly. They do not compare pixels.
- A 1x1 line is a sparkline. Early signal (the flag, or n below 14) uses a dashed moss line, a hatch, the chip "early signal", and a pebble row. n below 5 draws hollow dashed marks. n of 0 draws the raked empty state and no axes.
- The line block has no base band in v1, so the chart does not invent one. The hero detail is the exception: it draws the hold band from `docs/chart_spec.md` (-0.5 to 0.75) and counts nights in those fixed zones.
- Phone, cover, and inner portrait push a full-screen detail. The range pill is `1 wk` and `1 mo`. `3 mo` is shown when the block has 60 days or more. The hero detail draws the hold band and the smoothed line when the snapshot carries them, and adds "Nights by zone" and "Nights". A line detail adds "Nights" and, with at least 5 nights, "Where last night sits". A base band is drawn when the snapshot carries one. A columns detail draws signed minutes around a zero line and, on the full window, "Running total" and "By weekday". A scatter detail draws the trend through the anchor when the snapshot carries one, and adds the weekly slope and readings. A stacked detail adds each band on its own, uses the series label and ramp order when the snapshot carries them, and adds "Range share", one horizontal bar with the band label and percent on each segment, when total has at least 5 nights. A forest detail prints the interval level from the snapshot and omits it when the level is absent. A lag detail uses snapshot labels and the window length when they are present, and otherwise the local names. A non-hero detail takes the title, unit, and caption from the block when they are present. The hero detail keeps the verdict as its title and does not show a caption that only repeats n. A stale snapshot with a timestamp says "updated N h ago". Running total shows the last cumulative value in signed minutes. A tap on a lag well reads that cell: the lag word, together or opposite, rho, and n. The screen opens with no callout. A tap snaps to a night and draws one dense-glass line in the 32 dp lane. The glass is Haze (`dev.chrisbanes.haze` 2.2.0). JVM goldens show the callout chrome without the blur. Phone, cover, and inner portrait open by clipping from the tapped tile, radius `radius.tile` to 0, over 500 ms, and close with bloom close (320 ms). The back gesture scales the detail to 0.9 over the scrim. The landscape pane does not bloom. It mists out in 150 ms and the next detail mists in over 350 ms with a `space.xs` rise. Tiles above 1x1 show the "early signal" header chip, and the chart does not repeat it. A 1x1 cell keeps the hatch and the pebbles and does not show that chip.

Display text rules. Feature keys in a snapshot (for example an outcome key) never reach the screen as written. `lab.oura.app.chart.featureLabel` is the one mapping to short English names, with a title-case fallback for an unknown key, and text that is already human is left alone. Forest labels are measured: the label column is sized from the longest label up to a cap, a longer label wraps to two lines and then ends with an ellipsis, and rows grow with it. A blank outcome heading is not drawn. The outcome pill only appears when there are at least two outcomes to choose from, and it scrolls sideways instead of overflowing. Detail subtitles and captions wrap. The Home verdict steps down through the title tokens and then wraps, so the whole sentence is shown. The detail that is open (or the selected pane tile) is kept across rotation and fold changes: a landscape pane selection opens as the full-screen detail in portrait and the other way round. Status bar and navigation bar icons are dark on the light background (edge-to-edge). A strip in the ground color, as tall as the status bar inset, sits over the full-screen detail and the Home tray, so scrolled content stops at the bar instead of passing under the clock. In landscape the kicker and the title scroll with the tiles. The outcome pill fades its edge when it can scroll further. The account sheet scrolls when the window is short. The sheet is only reachable in live mode, so its goldens (`polish_account_*`) draw it with fake state.

To add a chart type, extend `ChartBody` with a layout function that returns marks and a Canvas that paints those marks from the tokens. Keep the tile footprints in `BriefGeometry` unchanged.
