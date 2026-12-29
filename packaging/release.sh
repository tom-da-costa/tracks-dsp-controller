#!/usr/bin/env sh
# GitHub release helper for .github/workflows/release.yml (needs the gh CLI).
#
#   packaging/release.sh env           print the release settings for this push, as shell exports
#                                      (eval "$(packaging/release.sh env)")
#   packaging/release.sh publish FILE… create the release with its files (rolling "main" release:
#                                      recreate it on the pushed commit; versioned release that
#                                      already exists: replace its files)
#
# Env: GH_TOKEN and GH_REPO (owner/name) for gh, plus GITHUB_REF / GITHUB_REF_NAME / GITHUB_SHA
# from the runner.
#
# A push of tag vX.Y.Z publishes release vX.Y.Z. A push to main publishes the pre-release "main"
# (tag main-latest; a tag cannot be named like the branch): it always holds the latest build of
# main, with fixed file names such as tracks-dsp-controller-main-linux-amd64.
set -eu

ROLLING_TAG="main-latest"

settings() {
  case "${GITHUB_REF:-}" in
    refs/tags/v*)
      echo "RELEASE_TAG=${GITHUB_REF_NAME}"
      echo "RELEASE_TITLE=${GITHUB_REF_NAME}"
      echo "ASSET_VERSION=${GITHUB_REF_NAME}"
      echo "ROLLING=false"
      echo "IMAGE_TAGS=${GITHUB_REF_NAME#v} latest"
      ;;
    refs/heads/main)
      echo "RELEASE_TAG=${ROLLING_TAG}"
      echo "RELEASE_TITLE=main"
      echo "ASSET_VERSION=main"
      echo "ROLLING=true"
      echo "IMAGE_TAGS=main"
      ;;
    *)
      echo "unsupported ref ${GITHUB_REF:-<none>}: push a vX.Y.Z tag or to main" >&2
      exit 1
      ;;
  esac
}

SETTINGS="$(settings)" # on its own line: a pipe would hide its failure on an unsupported ref
SETTINGS="$(echo "$SETTINGS" | sed 's/^/export /; s/=\(.*\)$/="\1"/')"
eval "$SETTINGS"

case "${1:-}" in
  env)
    echo "$SETTINGS"
    ;;
  publish)
    shift
    [ "$#" -gt 0 ] || { echo "nothing to publish" >&2; exit 1; }
    # Given its files, gh keeps the release a draft until they are all uploaded.
    if [ "$ROLLING" = "true" ]; then
      # Recreate the rolling release on the new commit: drop the release and its tag first.
      gh release delete "$RELEASE_TAG" --cleanup-tag --yes >/dev/null 2>&1 || true
      gh release create "$RELEASE_TAG" --prerelease --latest=false --target "$GITHUB_SHA" \
        --title "$RELEASE_TITLE" --notes "Latest build of the \`main\` branch, updated on every \
push: commit $GITHUB_SHA, $(date -u '+%Y-%m-%d %H:%M UTC').

Not a versioned release: use it to try the current state. The files keep the same names from one \
build to the next, so download links stay valid." "$@"
    elif gh release view "$RELEASE_TAG" >/dev/null 2>&1; then
      gh release upload "$RELEASE_TAG" "$@" --clobber # the workflow was run again
    else
      # The version's upgrade notes, if it has any, go above the generated list of changes.
      NOTES="$(awk -v title="## ${RELEASE_TAG#v}" \
        '/^## / { on = ($0 == title); next } on' docs/upgrade-notes.md)"
      [ -z "$NOTES" ] || NOTES="## Before you update
$NOTES
"
      gh release create "$RELEASE_TAG" --verify-tag --title "$RELEASE_TITLE" --generate-notes \
        --notes "$NOTES" "$@"
    fi
    echo "release $RELEASE_TAG published for $GITHUB_SHA"
    ;;
  *)
    echo "usage: $0 env | publish FILE..." >&2
    exit 2
    ;;
esac
