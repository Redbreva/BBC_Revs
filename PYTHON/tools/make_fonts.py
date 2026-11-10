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
import re
from pathlib import Path

REF = Path(__file__).resolve().parent.parent.parent / "REFERENCE"
out = REF / "fonts"
out.mkdir(exist_ok=True)

rom = (REF / "jsbeeb" / "os.rom").read_bytes()
assert len(rom) == 16384
(out / "mos_font.bin").write_bytes(rom[:768])

js = (REF / "jsbeeb" / "teletext_data.js").read_text()
body = js[js.index("new Uint8Array(["):js.rindex("]);")]
body = re.sub(r"//[^\n]*", "", body)
bits = [int(t) for t in re.findall(r"\b[01]\b", body.split("[", 1)[1])]
assert len(bits) == 96 * 60, len(bits)
rows = bytearray()
for i in range(0, len(bits), 6):
    v = 0
    for b in bits[i:i + 6]:
        v = (v << 1) | b
    rows.append(v)
(out / "teletext_font.bin").write_bytes(rows)
print("wrote", out / "mos_font.bin", "and", out / "teletext_font.bin")
