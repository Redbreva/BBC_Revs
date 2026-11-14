#!/bin/zsh
set -euo pipefail

cd "$(dirname "$0")"
cargo build --release

APP="Acornsoft Revs.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp target/release/acornsoft_revs "$APP/Contents/MacOS/acornsoft_revs"
chmod +x "$APP/Contents/MacOS/acornsoft_revs"

cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>
    <string>acornsoft_revs</string>
    <key>CFBundleIdentifier</key>
    <string>uk.co.acornsoft.revs</string>
    <key>CFBundleName</key>
    <string>Acornsoft Revs</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSMinimumSystemVersion</key>
    <string>11.0</string>
    <key>NSHighResolutionCapable</key>
    <true/>
</dict>
</plist>
PLIST

printf 'APPL????' > "$APP/Contents/PkgInfo"
echo "Built $PWD/$APP"
