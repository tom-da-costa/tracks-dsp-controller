#!/bin/sh
# Prototype: pydantic-core has no Android wheel on PyPI. Take Flet's builds, checked by hash.
# A release would build them from source in the CI instead.
set -eu
cd "$(dirname "$0")"
mkdir -p wheels
get() { # URL SHA256
  file="wheels/${1##*/}"
  [ -f "$file" ] || curl -fsSL "$1" -o "$file"
  echo "$2  $file" | sha256sum -c -
}
get https://pypi.flet.dev/-/ver_ToFTS/pydantic_core-2.50.4-1-cp313-cp313-android_24_arm64_v8a.whl \
  62090f1c725c391ed05fe85e2edc191a13592a323b9a384c08ee714f998f25df
get https://pypi.flet.dev/-/ver_1otiA2/pydantic_core-2.50.4-1-cp313-cp313-android_24_x86_64.whl \
  79ecbd15c1f0c02bee43f13bde2455786058937577db7805f54ad2648a94b097
