#!/bin/zsh
# Builds "Revs.app" (Swift) here. It is assembled and signed in a
# temporary folder outside iCloud Drive (which tags files with extended
# attributes that codesign refuses), then copied here; REVS_BUNDLE_OUT=<dir>
# also leaves a signed copy there, for packaging.
set -euo pipefail

cd "$(dirname "$0")"
swift build -c release
BIN="$(swift build -c release --show-bin-path)/RevsApp"

NAME="Revs.app"
VERSION="3.00"
BUILD_NUM="300"
WORK="$(mktemp -d)"
APP="$WORK/$NAME"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BIN" "$APP/Contents/MacOS/RevsApp"
chmod +x "$APP/Contents/MacOS/RevsApp"
# The core's resources (dashboard art, racing lines, circuits)
cp -R "$(dirname "$BIN")/Revs_RevsCore.bundle" "$APP/Contents/Resources/"

ICONSET="$WORK/AppIcon.iconset"
mkdir -p "$ICONSET"
"$BIN" --icon "$ICONSET/icon_512x512.png"
for sz in 16 32 128 256; do
    sips -z $sz $sz "$ICONSET/icon_512x512.png" --out "$ICONSET/icon_${sz}x${sz}.png" >/dev/null
    sz2=$((sz * 2))
    sips -z $sz2 $sz2 "$ICONSET/icon_512x512.png" --out "$ICONSET/icon_${sz}x${sz}@2x.png" >/dev/null
done
cp "$ICONSET/icon_512x512.png" "$ICONSET/icon_512x512@2x.png"
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"
rm -rf "$ICONSET"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>
    <string>RevsApp</string>
    <key>CFBundleIconFile</key>
    <string>AppIcon</string>
    <key>CFBundleIdentifier</key>
    <string>uk.co.redbreva.revs</string>
    <key>CFBundleDisplayName</key>
    <string>Revs</string>
    <key>CFBundleName</key>
    <string>Revs</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>${VERSION}</string>
    <key>CFBundleVersion</key>
    <string>${BUILD_NUM}</string>
    <key>LSMinimumSystemVersion</key>
    <string>14.0</string>
    <key>LSApplicationCategoryType</key>
    <string>public.app-category.racing-games</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>NSHumanReadableCopyright</key>
    <string>Revs is copyright Acornsoft (1985); converted from Mark Moxon's annotated source.</string>
    <key>GCSupportedGameControllers</key>
    <array>
        <dict>
            <key>ProfileName</key>
            <string>ExtendedGamepad</string>
        </dict>
    </array>
    <key>GCSupportsControllerUserInteraction</key>
    <true/>
</dict>
</plist>
PLIST

printf 'APPL????' > "$APP/Contents/PkgInfo"
# Signed ad hoc (no developer identity): Apple silicon needs a signature on
# the whole bundle for it to open cleanly once downloaded
xattr -cr "$APP"
codesign --force --deep -s - "$APP"
codesign --verify --deep --strict "$APP"
if [[ -n "${REVS_BUNDLE_OUT:-}" ]]; then
    rm -rf "$REVS_BUNDLE_OUT/$NAME"
    ditto --norsrc --noextattr "$APP" "$REVS_BUNDLE_OUT/$NAME"
fi
rm -rf "$NAME"
ditto --norsrc --noextattr "$APP" "$NAME"
rm -rf "$WORK"
echo "Built $PWD/$NAME"
