#!/bin/zsh
# Builds "Revs.app" (Swift) outside iCloud Drive, in
#   ~/Developer/Builds/BBC_Revs/Revs.app   (REVS_BUILD_DIR=<dir> to change it)
# with SwiftPM's build folder beside it. Nothing is built in the repo: iCloud
# tags files with extended attributes that codesign refuses, and it makes
# conflict copies ("Revs 2.app") when a build replaces files it is syncing.
# REVS_BUNDLE_OUT=<dir> also leaves a signed copy there, for packaging.
set -euo pipefail

cd "$(dirname "$0")"
BUILD_DIR="${REVS_BUILD_DIR:-$HOME/Developer/Builds/BBC_Revs}"
mkdir -p "$BUILD_DIR"
SCRATCH=(--scratch-path "$BUILD_DIR/.build")
swift build -c release "${SCRATCH[@]}"
BIN="$(swift build -c release "${SCRATCH[@]}" --show-bin-path)/RevsApp"

NAME="Revs.app"
VERSION="3.10.0"
BUILD_NUM="400"
WORK="$(mktemp -d)"
APP="$WORK/$NAME"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp "$BIN" "$APP/Contents/MacOS/RevsApp"
chmod +x "$APP/Contents/MacOS/RevsApp"
# The core's resources (dashboard art, racing lines, circuits)
cp -R "$(dirname "$BIN")/Revs_RevsCore.bundle" "$APP/Contents/Resources/"

mkdir -p assets
REFRAME="$HOME/Developer/BBCGameKit/Tools/reframe_icon.swift"
if [[ -f "assets/AppIcon_artwork.png" && -f "$REFRAME" ]]; then
    swift "$REFRAME" "assets/AppIcon_artwork.png" "assets/AppIcon.png"
elif [[ ! -f "assets/AppIcon.png" || "Sources/RevsApp/Icon.swift" -nt "assets/AppIcon.png" || "$BIN" -nt "assets/AppIcon.png" ]]; then
    "$BIN" --icon "assets/AppIcon.png"
fi

if [[ ! -f "assets/AppIcon.icns" || "assets/AppIcon.png" -nt "assets/AppIcon.icns" ]]; then
    ICONSET="$WORK/AppIcon.iconset"
    mkdir -p "$ICONSET"
    for sz in 16 32 128 256 512; do
        sips -s format png -z "$sz" "$sz" "assets/AppIcon.png" --out "$ICONSET/icon_${sz}x${sz}.png" >/dev/null
        sz2=$((sz * 2))
        sips -s format png -z "$sz2" "$sz2" "assets/AppIcon.png" --out "$ICONSET/icon_${sz}x${sz}@2x.png" >/dev/null
    done
    iconutil -c icns "$ICONSET" -o "assets/AppIcon.icns"
    rm -rf "$ICONSET"
fi
cp "assets/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"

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
rm -rf "$BUILD_DIR/$NAME"
ditto --norsrc --noextattr "$APP" "$BUILD_DIR/$NAME"
rm -rf "$WORK"
echo "Built $BUILD_DIR/$NAME"
