#!/usr/bin/env sh
# Sign an APK with the release key, in place of the signature it has, and check the result.
#   packaging/sign_apk.sh FILE.apk
#
# Env: ANDROID_HOME, and the key (docs/release.md): ANDROID_KEYSTORE_BASE64,
# ANDROID_KEYSTORE_PASSWORD, ANDROID_KEY_ALIAS, ANDROID_KEY_PASSWORD.
#
# Without the key, the APK keeps the debug signature of its build. That is refused for a version
# (tag vX.Y.Z): Android would not install it over the app already there.
set -eu
APK="$1"
APKSIGNER="$(find "$ANDROID_HOME/build-tools" -name apksigner | sort -V | tail -n 1)"

if [ -n "${ANDROID_KEYSTORE_BASE64:-}" ]; then
  KEYSTORE="$(mktemp)"
  trap 'rm -f "$KEYSTORE"' EXIT
  printf '%s' "$ANDROID_KEYSTORE_BASE64" | base64 -d > "$KEYSTORE"
  "$APKSIGNER" sign --ks "$KEYSTORE" --ks-key-alias "$ANDROID_KEY_ALIAS" \
    --ks-pass env:ANDROID_KEYSTORE_PASSWORD --key-pass env:ANDROID_KEY_PASSWORD "$APK"
else
  case "${GITHUB_REF:-}" in
    refs/tags/v*)
      echo "::error::no ANDROID_KEYSTORE_BASE64 secret: this APK could not update the installed app (docs/release.md)"
      exit 1
      ;;
  esac
  echo "::warning::no ANDROID_KEYSTORE_BASE64 secret: the APK keeps a debug signature (docs/release.md)"
fi
"$APKSIGNER" verify --print-certs "$APK"
