# 0016. Android screenshot tests

- Status: Proposed
- Date: 2026-12-02

## Context

ADR 0015 sets the review bar for a screen: at most 0.2 percent of pixels may change, and a stroke may not move by more than 2 dp. It does not name the library that records the goldens. The shell needs that choice before the first screen exists, because the goldens and the CI job depend on it.

Robolectric 4.18.1 is the newest stable release and it instruments through API 36. This shell's targetSdk is 37, which is the current stable platform, and Compose 1.13 requires compileSdk 37.2. Robolectric 4.19-beta-1 is the first release that instruments API 37.

## Decision

Golden screenshots use Roborazzi 1.80.0 on the JVM, with Robolectric 4.19-beta-1, GraphicsMode NATIVE, and mdpi qualifiers so one pixel is one dp. Goldens live under `android/app/src/test/snapshots/`. CI runs `verifyRoborazziDebug`.

The comparator allows a change of 0.002 of the image (0.2 percent of pixels). That is the ADR 0015 pixel bar. The 2 dp stroke bar is a review rule for a person comparing a golden with a mock. CI does not measure a stroke shift, and it does not compare a golden with an HTML mock.

## Consequences

- A layout or token change that moves more than 0.2 percent of pixels fails CI until the goldens are recorded again.
- Two runs of the same commit should differ by 0 pixels. The threshold is there for antialiasing, not for an unreviewed visual change.
- JVM screenshots do not show backdrop blur or the exact fonts a phone ships. This step draws no glass, so blur is not faked.
- Paparazzi 1.3.5 was the last stable Paparazzi release and it does not track AGP 9. I did not use it.
- When Robolectric 4.19 is stable I will move off the beta. Until then the pin stays explicit.

## Alternatives considered

- Paparazzi. It stopped at 1.3.5 while this project is on AGP 9.5.
- Robolectric 4.18.1 with targetSdk 36. That keeps a stable test runner and drops the current target platform. I kept targetSdk 37.
