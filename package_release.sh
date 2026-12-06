#!/bin/zsh
# Builds "Revs.app" and packages it for a GitHub release:
#   ~/Developer/Builds/BBC_Revs/dist/Revs-v<version>-macOS-arm64.dmg, .zip and
#   SHA256SUMS-v<version>.txt (outside iCloud Drive; REVS_BUILD_DIR to change it)
# Both downloads hold the app and its PDF user guide, built here from docs/guide/.
# Usage: ./package_release.sh 3.00
# Packaged from a signed copy outside iCloud Drive, so no extended attributes
# get into the archives.
set -euo pipefail

cd "$(dirname "$0")"
VERSION="${1:-3.00}"
BUILD_DIR="${REVS_BUILD_DIR:-$HOME/Developer/Builds/BBC_Revs}"
DIST="$BUILD_DIR/dist"
NAME="Revs-v${VERSION}-macOS-arm64"
OUT="$(mktemp -d)"

REVS_BUNDLE_OUT="$OUT" ./bundle_app.sh

# The user guide is built, not kept in git: it goes beside the app in both downloads.
python3 docs/guide/build_guide.py
GUIDE="Revs_UserGuide.pdf"

mkdir -p "$DIST"
rm -f "$DIST/${NAME}.zip" "$DIST/${NAME}.dmg" "$DIST/SHA256SUMS-v${VERSION}.txt"
STAGE="$OUT/stage"
mkdir -p "$STAGE/$NAME"
ditto --norsrc --noextattr "$OUT/Revs.app" "$STAGE/$NAME/Revs.app"
cp "$GUIDE" "$STAGE/$NAME/"
(cd "$STAGE" && ditto -c -k --norsrc --noextattr --keepParent "$NAME" "$DIST/${NAME}.zip")
ln -s /Applications "$STAGE/$NAME/Applications"
hdiutil create -volname "Revs ${VERSION}" -srcfolder "$STAGE/$NAME" -ov -format UDZO -fs HFS+ "$DIST/${NAME}.dmg" >/dev/null
rm -rf "$OUT"

(cd "$DIST" && shasum -a 256 "${NAME}.dmg" "${NAME}.zip" > "SHA256SUMS-v${VERSION}.txt")
ls -l "$DIST"
cat "$DIST/SHA256SUMS-v${VERSION}.txt"
