#!/bin/zsh
# Runs the tests in release mode (a debug build is far too slow), with
# SwiftPM's build folder outside iCloud Drive, beside the app bundle_app.sh builds.
set -euo pipefail
cd "$(dirname "$0")"
BUILD_DIR="${REVS_BUILD_DIR:-$HOME/Developer/Builds/BBC_Revs}"
mkdir -p "$BUILD_DIR"
swift test -c release --scratch-path "$BUILD_DIR/.build" "$@"
