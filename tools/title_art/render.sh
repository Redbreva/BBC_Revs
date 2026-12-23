#!/bin/zsh
# Renders the Hi-Res title art without opening Blender. Pictures and .blend files go to ~/Developer/Builds/Revs/title_art
set -euo pipefail
cd "$(dirname "$0")"
OUT="$HOME/Developer/Builds/Revs/title_art"; mkdir -p "$OUT"
B=(/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python)
python3 paint.py; python3 logo.py
$B scene.py -- "$OUT/helmet_hi.png" 1800 256 45
$B title3d.py -- "$OUT/logo.png" logo 200
$B title3d.py -- "$OUT/flag.png" flag 160
python3 mock.py
