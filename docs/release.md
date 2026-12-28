# Distribution and releases

The launch modes of the [README](../README.md#usage) and how each is produced.

| Mode | Built by | Output |
|---|---|---|
| `uv run` from a clone | `make web` (Node 22 or Docker) | the UI in `src/tracks_dsp_controller/web/`, git-ignored |
| Standalone executable | `packaging/exe.Dockerfile` (Linux, any arch) and `packaging/build_exe.sh` (Windows runner) | `tracks-dsp-controller-vX.Y.Z-linux-amd64`, `…-linux-arm64`, `…-windows-amd64.exe` (the simulator is its `sim` command), attached to the GitHub release |
| Android app | `android/` (Gradle, in `.github/workflows/release.yml`) | `tracks-dsp-controller-vX.Y.Z-android.apk`, attached to the GitHub release |
| `docker run` / `docker compose` | `Dockerfile` (multi-arch with buildx) | `ghcr.io/tom-da-costa/tracks-dsp-controller:X.Y.Z` and `:latest` (`:main` for the rolling build) |

## The rolling "main" release

Every push to `main` publishes the pre-release **main** (git tag `main-latest`: a tag cannot share
the branch's name). It is rebuilt from scratch on each push. The release and its tag are recreated
on the new commit, so it only ever holds the latest build. Its files keep fixed names, so links stay valid:

```
https://github.com/tom-da-costa/tracks-dsp-controller/releases/download/main-latest/tracks-dsp-controller-main-linux-amd64
https://github.com/tom-da-costa/tracks-dsp-controller/releases/download/main-latest/tracks-dsp-controller-main-windows-amd64.exe
```

Nothing is published unless the unit and end-to-end tests pass on that commit. The Docker image is
tagged `:main`. Being a pre-release, it never shows as the "latest release".

## The web UI in the builds

The built UI is not in git, so every artefact builds it from `web/` at the same commit:

- the Dockerfiles (`Dockerfile`, `packaging/*.Dockerfile`) in a Node stage;
- the Windows and Android jobs with the `.github/actions/build-web` action.

The `docker` CI job builds the image on every pull request and checks that it serves the UI.

## Making a release

1. Set `version = "X.Y.Z"` in `pyproject.toml`, run `uv lock`, commit
   `chore: release X.Y.Z` directly on `main` (no pull request) and push.
2. Tag and push: `git tag vX.Y.Z && git push origin vX.Y.Z`.
3. `.github/workflows/release.yml` (the same workflow builds the rolling "main" release):
   1. checks that the tag matches the version and runs the tests;
   2. creates the release (`packaging/release.sh prepare`, with the `gh` CLI);
   3. builds the executable of each platform, runs `--version` and `sim --version` on it and
      attaches it;
   4. builds the Android APK, checks its signature and attaches it;
   5. builds and pushes the multi-arch Docker image to `ghcr.io`.

## How the release jobs build

Everything runs on GitHub-hosted runners with the automatic Actions token. The only secrets
are the optional Android signing key (below).

| Job | Runner | How |
|---|---|---|
| `exe-linux` amd64 | `ubuntu-24.04` | `packaging/exe.Dockerfile` (Debian bookworm, so the executable runs on glibc ≥ 2.36: Debian 12, Raspberry Pi OS bookworm, Ubuntu 24.04) |
| `exe-linux` arm64 | `ubuntu-24.04-arm` | same Dockerfile, built natively on the arm64 runner (no emulation) |
| `exe-windows` | `windows-latest` | `build-web`, then `packaging/build_exe.sh` under Git Bash, Python 3.12 from `actions/setup-python` |
| `apk` | `ubuntu-latest` | `build-web`, `actions/setup-java` (JDK 17), the runner's Android SDK, `./gradlew assembleRelease` in `android/` |
| `docker` | `ubuntu-latest` | `docker/build-push-action`, amd64 + arm64 (arm64 through QEMU), layer cache in the Actions cache |

The first push creates the `tracks-dsp-controller` package on `ghcr.io`. GitHub makes a new package
private: set it to **public** once, in the package settings (Package settings › Change
visibility), so that `docker pull` works without logging in.

## Building locally

```bash
# Linux executable for this machine's architecture
docker buildx build --build-arg NAME=tracks-dsp-controller-linux-amd64 -f packaging/exe.Dockerfile -o dist .
# Linux arm64 on an amd64 machine (needs QEMU binfmt:
#   docker run --privileged --rm tonistiigi/binfmt --install arm64)
docker buildx build --platform linux/arm64 --build-arg NAME=tracks-dsp-controller-linux-arm64 \
  -f packaging/exe.Dockerfile -o dist .
# Windows, cross-built with Wine (the release uses a real Windows runner instead)
docker buildx build --build-arg NAME=tracks-dsp-controller-windows-amd64 -f packaging/windows.Dockerfile -o dist .
# Docker image
docker build -t tracks-dsp-controller .
```

Without Docker, `packaging/build_exe.sh` builds the executable for the
current platform; it needs Python ≥ 3.12, uv and the built UI (`make web`).

## Android signing key

Android installs an update only when it is signed with the same key as the installed app. The
release APK is therefore signed with a key that never changes and stays with the owner. Without
the secrets below, the `apk` job signs with a throwaway debug key and logs a warning: such an
APK cannot be updated by a properly signed one (uninstall it first).

Create the key once, keep the `.jks` file and its passwords safe, outside the repository:

```bash
keytool -genkeypair -v -keystore tracks-dsp.jks -alias tracks-dsp \
  -keyalg RSA -keysize 4096 -validity 10000
base64 -w0 tracks-dsp.jks   # the value of ANDROID_KEYSTORE_BASE64
```

Then add these repository secrets (Settings › Secrets and variables › Actions):

| Secret | Value |
|---|---|
| `ANDROID_KEYSTORE_BASE64` | the keystore, base64-encoded |
| `ANDROID_KEYSTORE_PASSWORD` | the keystore's password |
| `ANDROID_KEY_ALIAS` | `tracks-dsp` |
| `ANDROID_KEY_PASSWORD` | the key's password |

## Status of the artefacts

| Artefact | Built | Smoke-tested |
|---|---|---|
| Android APK | yes, about 3 MB | yes, on an Android 15 emulator: login to a server on the host over `http://` and to a `--tls-self-signed` one (certificate asked once, then pinned across restarts); session kept across restarts; preset export (Save as) and import (file picker). On a real phone and on a Wi-Fi network without internet: still to be checked |
| Docker image (amd64) | yes, 236 MB | yes: demo mode, `/api/health`, Docker `HEALTHCHECK` reports healthy; `compose.sim.yaml` (app + `sim`) online |
| Linux amd64 executable | yes, 34 MB | yes: `--version`, demo mode, UI served |
| Windows amd64 executable | in CI, on a Windows runner | `--version` in CI. The earlier Wine cross-build failed to load `python312.dll` under Wine; still to be checked by hand on a real Windows machine |
| Linux arm64 executable, arm64 image | in CI (native arm64 runner; image through QEMU) | `--version` in CI for the executable |
