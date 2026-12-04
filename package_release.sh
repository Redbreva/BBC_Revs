#!/bin/zsh
# Builds "Revs.app" and packages it for a GitHub release:
#   dist/Revs-<version>-macOS-arm64.dmg, .zip and SHA256SUMS-<version>.txt
# Usage: ./package_release.sh 3.00
# Packaged from a signed copy outside iCloud Drive, so no extended attributes
# get into the archives.
set -euo pipefail

cd "$(dirname "$0")"
VERSION="${1:-3.00}"
NAME="Revs-${VERSION}-macOS-arm64"
OUT="$(mktemp -d)"

REVS_BUNDLE_OUT="$OUT" ./bundle_app.sh

mkdir -p dist
rm -f "dist/${NAME}.zip" "dist/${NAME}.dmg" "dist/SHA256SUMS-${VERSION}.txt"
(cd "$OUT" && ditto -c -k --norsrc --keepParent "Revs.app" "$OLDPWD/dist/${NAME}.zip")

STAGE="$OUT/stage"
mkdir -p "$STAGE"
ditto --norsrc --noextattr "$OUT/Revs.app" "$STAGE/Revs.app"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "Revs ${VERSION}" -srcfolder "$STAGE" -ov -format UDZO -fs HFS+ "dist/${NAME}.dmg" >/dev/null
rm -rf "$OUT"

(cd dist && shasum -a 256 "${NAME}.dmg" "${NAME}.zip" > "SHA256SUMS-${VERSION}.txt")
ls -l dist
cat "dist/SHA256SUMS-${VERSION}.txt"
