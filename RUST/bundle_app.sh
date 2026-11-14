#!/bin/zsh
set -euo pipefail

cd "$(dirname "$0")"
cargo build --release

# Assembled and signed in a temporary folder outside iCloud Drive (which tags
# files with extended attributes that codesign refuses), then copied here
NAME="Acornsoft Revs.app"
WORK="$(mktemp -d)"
APP="$WORK/$NAME"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cp target/release/acornsoft_revs "$APP/Contents/MacOS/acornsoft_revs"
chmod +x "$APP/Contents/MacOS/acornsoft_revs"

# Generate a clean 512x512 macOS .icns icon using pure Python + iconutil
ICONSET="$(mktemp -d)/AppIcon.iconset"
mkdir -p "$ICONSET"
/usr/bin/python3 - "$ICONSET/icon_512x512.png" <<'PY'
import struct, sys, zlib

W = H = 512
rows = []
for y in range(H):
    row = bytearray([0])  # filter type 0
    for x in range(W):
        # Rounded square mask (radius 96)
        dx = max(0, 96 - x, x - (W - 1 - 96))
        dy = max(0, 96 - y, y - (H - 1 - 96))
        in_box = (dx * dx + dy * dy) <= 96 * 96
        if not in_box:
            row.extend((0, 0, 0, 0))
            continue
        # Sky-to-track gradient background
        if y < 270:
            t = y / 270.0
            r, g, b = int(10 + 25 * t), int(35 + 75 * t), int(150 + 95 * t)
        elif y < 292:
            # Horizon grass strip
            r, g, b = 0, 210, 0
        else:
            # Asphalt track with perspective kerbs & centre dashes
            t = (y - 292) / (H - 292)
            half_w = 18 + t * 210
            cx = abs(x - W / 2)
            if cx < half_w:
                if abs(cx - half_w) < 10 + t * 14:
                    # Red/white kerb
                    stripe = (int(y / (10 + 18 * t))) % 2
                    r, g, b = (235, 30, 30) if stripe == 0 else (245, 245, 245)
                elif cx < 3 + t * 5 and (int(y / (14 + 16 * t)) % 2 == 0):
                    r, g, b = 245, 245, 245
                else:
                    r, g, b = 28, 30, 36
            else:
                r, g, b = 0, 175, 0
        # Top yellow/red/cyan "REVS" accent bar
        if 54 <= y < 74 and 64 <= x < W - 64:
            if x < 200:
                r, g, b = 245, 40, 40
            elif x < 312:
                r, g, b = 250, 215, 20
            else:
                r, g, b = 20, 220, 245
        # Subtle border
        if x < 16 or x >= W - 16 or y < 16 or y >= H - 16 or (dx * dx + dy * dy) > 84 * 84:
            r, g, b = int(r * 0.7 + 40), int(g * 0.7 + 40), int(b * 0.7 + 50)
        row.extend((r, g, b, 255))
    rows.append(bytes(row))

raw = b"".join(rows)
def chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

png = (
    b"\x89PNG\r\n\x1a\n"
    + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 6, 0, 0, 0))
    + chunk(b"IDAT", zlib.compress(raw, 6))
    + chunk(b"IEND", b"")
)
with open(sys.argv[1], "wb") as f:
    f.write(png)
PY

for sz in 16 32 128 256; do
    sips -z $sz $sz "$ICONSET/icon_512x512.png" --out "$ICONSET/icon_${sz}x${sz}.png" >/dev/null
    sz2=$((sz * 2))
    sips -z $sz2 $sz2 "$ICONSET/icon_512x512.png" --out "$ICONSET/icon_${sz}x${sz}@2x.png" >/dev/null
done
cp "$ICONSET/icon_512x512.png" "$ICONSET/icon_512x512@2x.png"
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"
rm -rf "$(dirname "$ICONSET")"

cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>
    <string>acornsoft_revs</string>
    <key>CFBundleIconFile</key>
    <string>AppIcon</string>
    <key>CFBundleIdentifier</key>
    <string>uk.co.acornsoft.revs</string>
    <key>CFBundleName</key>
    <string>Acornsoft Revs</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>2.10</string>
    <key>CFBundleVersion</key>
    <string>210</string>
    <key>LSMinimumSystemVersion</key>
    <string>11.0</string>
    <key>NSHighResolutionCapable</key>
    <true/>
</dict>
</plist>
PLIST

printf 'APPL????' > "$APP/Contents/PkgInfo"
# Sign it ad hoc (no developer identity): Apple silicon needs a signature on
# the whole bundle for it to open cleanly once it has been downloaded
xattr -cr "$APP"
codesign --force --deep -s - "$APP"
codesign --verify --deep --strict "$APP"
# A signed copy for packaging (zip it from here: no extended attributes)
if [[ -n "${REVS_BUNDLE_OUT:-}" ]]; then
    rm -rf "$REVS_BUNDLE_OUT/$NAME"
    ditto --norsrc --noextattr "$APP" "$REVS_BUNDLE_OUT/$NAME"
fi
rm -rf "$NAME"
ditto --norsrc --noextattr "$APP" "$NAME"
rm -rf "$WORK"
echo "Built $PWD/$NAME"
