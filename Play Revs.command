#!/bin/sh
# Double-click to play Revs (the exact Python conversion, native runner).
# The first time, it sets up .venv with pygame-ce (PYTHON/requirements.txt);
# main.py then offers to fetch the original game data if PYTHON/Data/ is missing.
cd "$(dirname "$0")" || exit 1
VENV_PY=".venv/bin/python"

if ! "$VENV_PY" -c "import pygame" >/dev/null 2>&1; then
    echo "Revs needs Python 3 and the pygame-ce package (about 10 MB, from PyPI),"
    echo "installed into a private .venv folder here."
    printf "Set it up now? [Y/n] "
    read answer
    case "$answer" in
        ""|y|Y|yes|YES) ;;
        *) echo "Not set up."; exit 1 ;;
    esac
    if ! command -v python3 >/dev/null 2>&1; then
        echo "Python 3 is not installed: get it from https://www.python.org/downloads/"
        exit 1
    fi
    python3 -m venv .venv && "$VENV_PY" -m pip install --quiet -r PYTHON/requirements.txt || {
        echo "Setup failed."; exit 1; }
fi

cd PYTHON && exec "../$VENV_PY" main.py "$@"
