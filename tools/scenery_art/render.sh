#!/bin/zsh
# Renders the trees, the grandstand and the pits for the Hi-Res game view again,
# works out where they stand, and puts it all where the game loads it.
#   tools/scenery_art/render.sh [WORKDIR]
# Blender/Scenery.blend is the finished models: edit it by hand and run this.
# trees3d.py and stands3d.py built them; running those again replaces everything
# in the collections Trees, Stand and Pits. Needs the app built (bundle_app.sh)
# and the game data, as the circuits are surveyed with the game's own routine.
# RES=<dir> puts the results there instead; SAMPLES=<n> is for quick trials.
set -euo pipefail
cd "$(dirname "$0")/../.."
W="${1:-$HOME/Developer/Builds/Revs/scenery}"
RES="${RES:-Sources/RevsCore/Resources}"
B="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
APP="${REVS_BUILD_DIR:-$HOME/Developer/Builds/BBC_Revs}/.build/release/RevsApp"
mkdir -p "$W/art" "$W/survey" "$RES"
"$B" --background Blender/Scenery.blend --python-exit-code 1 --python-expr "
g = {'OUT': '$W/art', 'SAMPLES': ${SAMPLES:-160}}
for f in ('studio', 'pictures'): exec(compile(open('tools/scenery_art/' + f + '.py').read(), f, 'exec'), g)"
for p in tree_0 tree_1 tree_2 tree_3 stand_seats stand_front stand_side stand_back roof pits_front pits_side; do
    cp "$W/art/$p.png" "$RES/$p.png"
done
"$APP" --survey "$W/survey"
python3 tools/scenery_art/place.py "$W/survey" Sources/RevsCore/Resources/track_circuits.json "$RES/scenery.json"
