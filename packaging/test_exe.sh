#!/usr/bin/env sh
# Run the end-to-end tests (tests/e2e) on a standalone executable: it plays both the simulated DSP
# and the app, two processes that talk over TCP.
#   packaging/test_exe.sh dist/<name>     (run from the repository root; needs uv)
set -eu
[ -f "$1" ] || { echo "no such file: $1" >&2; exit 1; }
EXE="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*) EXE="$(cygpath -m "$EXE")" ;; # /d/a/… means nothing to Python
esac
# Only this folder: pytest would load the other tests too, and some do not load on Windows.
TDSP_E2E_APP_CMD="'$EXE'" TDSP_E2E_SIM_CMD="'$EXE' sim" uv run --locked pytest tests/e2e -m e2e -v
