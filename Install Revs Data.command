#!/bin/sh
# Double-click to fetch the original game data into PYTHON/Data/ (see PYTHON/install_data.py).
cd "$(dirname "$0")/PYTHON" || exit 1
python3 -I install_data.py
echo
printf "Press RETURN to close this window. "
read _
