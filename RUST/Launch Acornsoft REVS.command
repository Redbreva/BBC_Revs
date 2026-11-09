#!/bin/zsh
cd "$(dirname "$0")"
if [[ -x "./Acornsoft REVS.app/Contents/MacOS/acornsoft_revs" ]]; then
    exec "./Acornsoft REVS.app/Contents/MacOS/acornsoft_revs"
elif [[ -x "./target/release/acornsoft_revs" ]]; then
    exec "./target/release/acornsoft_revs"
else
    cargo run --release --offline
fi
