# Android app

The Android app is a native wrapper around the web UI, with nothing on top of it. The APK bundles
the built UI (`src/tracks_dsp_controller/web/`, copied in at build time) and shows it in
a full-screen WebView. At login, the UI asks which server to use. The *Server* field and the token
used with a server on another origin are in `web/src/lib/backend.ts`.

The APK is attached to every GitHub release (`tracks-dsp-controller-vX.Y.Z-android.apk`), and to
the rolling **main** pre-release. It is not on the Play Store. There is no iOS app: on an iPhone,
add the web app to the home screen.

## What the app adds to the web UI

| | How |
|---|---|
| Traffic over Wi-Fi, even with no internet | `ConnectivityManager.bindProcessToNetwork` on the Wi-Fi network. Without it, Android sends traffic over mobile data when the Wi-Fi has no internet access, and the LAN address cannot be reached. |
| Full screen, screen kept on | Immersive mode (swipe from the edge to show the bars) and `FLAG_KEEP_SCREEN_ON` |
| Servers in plain `http://` | The UI is served at `http://appassets.androidplatform.net/` (`WebViewAssetLoader`), so calls to an `http://` server are not mixed content. Cleartext is allowed (`network_security_config.xml`). |
| Self-signed certificate (the server's default over HTTPS) | Asked once per server with its SHA-256 fingerprint, then pinned (`CertificateTrust`). A changed certificate is asked about again. |
| Preset files | Export: the UI calls `TdspAndroid.saveFile`, which opens Android's *Save as* (a WebView ignores `<a download>`). Import: `<input type=file>` opens Android's file picker. |
| App version | `TdspAndroid.appVersion()`. The UI warns when it differs from the server's minor version. |

The bridge is `window.TdspAndroid` (`web/src/lib/native.ts`). In a browser it is absent and the
UI behaves as before.

## Build

You need JDK 17 and the Android SDK (platform 35). Android Studio has both, or install them
without it:

```bash
# JDK 17 (any distribution), then the SDK command-line tools into ~/Android/Sdk:
#   https://developer.android.com/studio#command-line-tools-only
export JAVA_HOME=/path/to/jdk-17 ANDROID_HOME=~/Android/Sdk
sdkmanager "platform-tools" "platforms;android-35" "build-tools;35.0.0"

make apk   # builds the UI (Node 22 or Docker), then lint + debug and release APKs in android/app/build/outputs/apk/
```

The version is the project's (`pyproject.toml`): `versionName` 0.13.0, `versionCode` 1300.

### Signing

The release build is signed with the key named by these environment variables:

- `ANDROID_KEYSTORE_PATH`
- `ANDROID_KEYSTORE_PASSWORD`
- `ANDROID_KEY_ALIAS`
- `ANDROID_KEY_PASSWORD`

When they are absent, it is signed with the debug key. Android installs an update only if it is
signed with the same key as the installed app: always use the same release key. The release
workflow does not use these variables: it builds with the debug key and signs in a separate job
([docs/release.md](../docs/release.md#android-signing-key)).

## Test

- On an emulator:
  - `emulator -avd <name>`, then `adb install -r app/build/outputs/apk/debug/app-debug.apk`;
  - a server on the computer is reached at `10.0.2.2`, e.g. `10.0.2.2:8080` in the *Server* field.
- Debug builds allow WebView debugging: open `chrome://inspect` in Chrome on the computer.
- The CI keeps the debug APK of every run for 2 days: artifact `android-apk-debug` on the run's
  page (Actions › the CI run › *Artifacts*). Each run signs it with a different debug key:
  uninstall the app before installing one from another run or a release.
- On a phone: install the APK (allow *Install unknown apps* for the browser or file manager that
  opens it).
