#!/bin/zsh
# Renders the Hi-Res track select and pits art without opening Blender (run title_art/render.sh first: the driver
# wears its helmet). Pictures go to ~/Developer/Builds/Revs/screen_art. In track_circuits.json a car on the start
# line is at entry 32, on every track.
set -euo pipefail
cd "$(dirname "$0")"
OUT="$HOME/Developer/Builds/Revs/screen_art"; HELMET="$HOME/Developer/Builds/Revs/title_art/revs_helmet.blend"; mkdir -p "$OUT"
B=(/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python)
C="$(cd ../.. && pwd)/Sources/RevsCore/Resources/track_circuits.json"
for t in BrandsHatch DoningtonPark Nurburgring OultonPark Silverstone Snetterton; do $B track3d.py -- $t "$OUT/track_$t.png" 1200 160 "$C" 32; done
$B car3d.py -- "$OUT/car.png" 2048 900 256 20 20 "$HELMET"
mkdir -p "$OUT/wings"; $B car3d.py -- "$OUT/car.png" 2048 900 160 20 20 "$HELMET" "$OUT/wings"
python3 screens.py
python3 bake.py   # writes Sources/RevsCore/Resources/menu_*.jpg and wing_*.jpg
