#!/bin/zsh
# Renders the cockpit, the other drivers' cars and the icon's car again, and
# puts them where the game loads them. About 15 minutes on Apple silicon.
#   tools/cockpit_art/render.sh [WORKDIR]
# Blender/Cockpit.blend is the finished cockpit: edit it by hand and run this.
# cockpit3d.py built it from Pits_car.blend (faces.py draws its dials); running
# that again replaces every object whose name starts with "ck ".
set -euo pipefail
cd "$(dirname "$0")/../.."
W="${1:-$HOME/Developer/Builds/Revs/cockpit/renders}"
B="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
mkdir -p "$W"
"$B" --background Blender/Cockpit.blend --python tools/cockpit_art/wheels.py -- "$W"
"$B" --background Blender/Pits_car.blend --python tools/cockpit_art/car_views.py -- "$W" 96 \
    icon,rear_black,rear_red,rear_white,rear_green,front_black,front_red,front_white,front_green
python3 tools/cockpit_art/pack.py "$W" Sources/RevsCore/Resources assets
