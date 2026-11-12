"""
Extracts the two fonts Revs needs into REFERENCE/fonts/ (git-ignored):

  mos_font.bin       the BBC MOS 1.20 character definitions (ASCII 32-127,
                     8 bytes each) that OSWORD 10 returns, from the start of
                     the OS ROM
  teletext_font.bin  the SAA5050 mode 7 character set (codes 32-127, ten
                     6-bit rows each), from jsbeeb's teletext_data.js

Sources (downloaded once into REFERENCE/jsbeeb/):
  https://github.com/mattgodbolt/jsbeeb  public/roms/os.rom, src/teletext_data.js

    ../.venv/bin/python -I tools/make_fonts.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from revs import gamedata  # noqa: E402

REF = gamedata.REFERENCE_DIR
out = REF / "fonts"
out.mkdir(exist_ok=True)
(out / "mos_font.bin").write_bytes(gamedata.mos_font((REF / "jsbeeb" / "os.rom").read_bytes()))
(out / "teletext_font.bin").write_bytes(
    gamedata.teletext_font((REF / "jsbeeb" / "teletext_data.js").read_text()))
print("wrote", out / "mos_font.bin", "and", out / "teletext_font.bin")
