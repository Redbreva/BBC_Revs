#!/bin/zsh
# Builds ../../Revs_UserGuide.docx from Revs_UserGuide.md.
# Edit the wording in Revs_UserGuide.md, not in the .docx: a rebuild replaces it.
# Needs pandoc; the styles come from reference.docx.
set -e
cd "${0:A:h}"
tmp=$(mktemp -d)
pandoc Revs_UserGuide.md --resource-path=. -o "$tmp/raw.docx" --reference-doc reference.docx
python3 post_process.py "$tmp/raw.docx" ../../Revs_UserGuide.docx
rm -r "$tmp"
if command -v wordcraft-cli >/dev/null || [ -x ~/.local/bin/wordcraft-cli ]; then
  ${commands[wordcraft-cli]:-~/.local/bin/wordcraft-cli} info ../../Revs_UserGuide.docx | grep '"pages"'
fi
