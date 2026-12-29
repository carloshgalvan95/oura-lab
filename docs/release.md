# Release

This is how a signed Android build of the app is cut and installed on the owner's phone. A tag starts the build, and a GitHub Release carries the APK. Nothing secret or environment specific is stored in this repository. The signing key and the prod app settings live in GitHub.

The workflow is `.github/workflows/release.yml`. The Gradle side is in `android/app/build.gradle.kts`.

## What a release is

- Push a tag named `vMAJOR.MINOR.PATCH`, for example `v0.1.0`. Any other `v*` tag fails in the first step.
- The tagged commit must be on `main`.
- The workflow builds one universal APK of the `release` variant, signed with the release key and configured for prod. It checks the signature with `apksigner`, then attaches `oura-lab-<version>.apk` and `oura-lab-<version>.apk.sha256` to a GitHub Release for the tag. The release notes are generated from the merged pull requests.
- `applicationId` stays `lab.oura.app`.

### Version scheme

`versionName` is the tag without the leading `v`. `versionCode` is computed from the same tag, so a tag always gives the same code:

```
versionCode = MAJOR * 1000000 + MINOR * 1000 + PATCH
```

`v0.1.0` is 1000, `v0.1.1` is 1001, `v0.2.0` is 2000, and `v1.0.0` is 1000000. The code grows with the version, which is what Android needs to accept an update. MINOR and PATCH must be at most 999, and MAJOR at most 2000, so the code stays below the Android limit. Never reuse or lower a version: a phone does not install an APK with a lower `versionCode` over a higher one.

A local or CI build without these settings uses `versionName` `0.0.0` and `versionCode` `1`.

### Shrinking

The release variant keeps R8 and resource shrinking off (`isMinifyEnabled = false`). A minified build compiles, but it was not run on a device, and the unit tests and screenshot goldens run on the debug variant, so nothing would catch a crash caused by removed serialization or Compose code. The APK is about 2.5 MB, so the saving is small. If you turn it on later, enable `isMinifyEnabled` and `isShrinkResources`, add keep rules for the `kotlinx.serialization` models in `android/app/proguard-rules.pro`, and install the signed APK on a phone or emulator, then sign in and open every tile and detail before tagging.

The pull request workflow `android.yml` builds the release variant unsigned on every pull request that touches the app, so a failure that only exists in the release configuration shows up before a tag.

## One time setup

### 1. Create the keystore

Run this on your own machine, not in the repository. Pick your own file name, alias, and passwords.

```
keytool -genkeypair -v \
  -keystore <path-to>/oura-lab-release.jks \
  -storetype PKCS12 \
  -alias <key-alias> \
  -keyalg RSA -keysize 4096 \
  -validity 10000 \
  -dname "CN=<your name>"
```

`keytool` asks for the store password and the key password. With PKCS12 both are the same value, so use one strong password.

Check it:

```
keytool -list -v -keystore <path-to>/oura-lab-release.jks
```

Note the SHA-256 fingerprint of the certificate. Later, Obtainium and Android compare the signing certificate on every update, so it must stay the same for the life of the app.

### 2. Back it up

If the key is lost, no update can be installed over the existing app. The phone would need an uninstall first, and the local cache and sign-in would be lost.

- Keep at least two copies of the `.jks` file on separate media, for example a password manager attachment and an encrypted drive.
- Store the store password, the key alias, and the key password in the password manager, next to the file.
- Write the certificate SHA-256 fingerprint down. It lets you confirm a restored copy is the right key.
- Never commit the file, never put it in a chat or an issue, and never keep it inside the repository directory.

### 3. Create the GitHub environment

Use a dedicated environment named `release` (Settings, Environments), not `prod`.

- `prod` holds the AWS deploy role and gates infrastructure changes. A release has a different risk: it holds the signing key. Separate environments keep the key out of the deploy job and the AWS settings out of the release job, and each can have its own reviewers.
- Restrict deployment to tags that match `v*`, and optionally add yourself as a required reviewer, so a stray tag does not sign anything without a pause.

Secrets of the `release` environment (names only):

| Name | Content |
| --- | --- |
| `ANDROID_KEYSTORE_BASE64` | The keystore file encoded with `base64` on one line. |
| `ANDROID_KEYSTORE_PASSWORD` | The store password. |
| `ANDROID_KEY_ALIAS` | The key alias. |
| `ANDROID_KEY_PASSWORD` | The key password. |

Encode the file with `base64 -w0 <path-to>/oura-lab-release.jks` (Linux) or `base64 -i <path-to>/oura-lab-release.jks | tr -d '\n'` (macOS), and paste the result as the secret value.

Variables of the `release` environment (names only). They are the prod stack outputs and parameters, and they are not secrets, because the app carries them.

| Name | Required | Content |
| --- | --- | --- |
| `OURA_LAB_API_BASE_URL` | yes | HTTPS base URL of the prod HTTP API. |
| `OURA_LAB_COGNITO_DOMAIN` | yes | Prod Cognito hosted UI domain. |
| `OURA_LAB_COGNITO_CLIENT_ID` | yes | Prod public app client id. |
| `OURA_LAB_COGNITO_REDIRECT_URI` | no | Must equal the `CognitoCallbackUri` of the prod stack. Blank keeps the app default. |
| `OURA_LAB_OURA_RETURN_URI` | no | Must equal the `AppReturnUri` of the prod stack. Blank keeps the app default. |

The first three are required. If one is blank the app would silently fall back to fixture mode, so the workflow stops instead. The two redirect values are the same as `COGNITO_CALLBACK_URI` and `APP_RETURN_URI` of the `prod` environment, if the stack uses non-default values.

If a secret or a required variable is missing, the build job fails in a step named "Check the signing and app settings exist" and lists the names that are empty, without printing any value. Gradle also refuses to build the release variant when `OURA_LAB_REQUIRE_RELEASE_SIGNING=true` and a signing setting is missing.

## Cut a release

1. Merge what you want to ship into `main` and wait for CI to pass.
2. Pick the next version. Bump MINOR for new screens, PATCH for fixes.
3. Tag the merged commit and push the tag:

```
git checkout main
git pull --ff-only
git tag -a v0.1.0 -m "v0.1.0"
git push origin v0.1.0
```

4. Watch the `release` workflow. When it ends, the release page of the tag has the APK and the checksum file.
5. A tag cannot be reused. If a release is wrong, fix it on `main` and cut the next PATCH. To drop a bad release, delete the GitHub Release and the tag, and use a new version.

## Install with Obtainium

[Obtainium](https://obtainium.imranr.dev/) installs and updates apps straight from GitHub Releases.

1. Install Obtainium on the phone.
2. Add an app, paste the URL of this GitHub repository as the source, and keep the source type as GitHub.
3. Because the repository can have other releases or assets, set the APK filter to `oura-lab-.*\.apk$`, so the checksum file is ignored.
4. If the repository is private, add a GitHub personal access token to Obtainium with read access to this repository only.
5. Install. Obtainium checks for new releases on its own schedule, and Android asks for confirmation on each update.

To check a download by hand, compare the hash of the file with the checksum file:

```
sha256sum -c oura-lab-<version>.apk.sha256
```

Android keeps the signing certificate of the installed app and refuses an update signed with another key. This is why the keystore backup matters.

## Next step: Developer Console limited distribution

When the app moves to the Play Console, use limited distribution (an internal or closed track, with a tester list) instead of a public listing. Play requires an Android App Bundle and its own signing flow (Play App Signing, with this key as the upload key), a privacy policy URL, and the data safety form. The app is read only and chart only and holds no health data in the repository, but the form still has to describe what the app reads from the API. The same version scheme applies, and `versionCode` must be unique per upload. This needs a separate change to the workflow (`bundleRelease` and an upload step), and it is not part of this release.
