"""
The original game data the conversion runs on, and where it comes from.

None of it is in this repository: the game binaries are Acornsoft's and the
fonts are from Acorn's MOS ROM and the Mullard SAA5050. install_data.py
fetches them from the public repositories they are published in, pinned to
one commit each, into PYTHON/Data/ (git-ignored), and checks every file
against the SHA-256 below: these are the exact bytes tools/verify.py proved
the conversion against.

The game looks in Data/ first, then in REFERENCE/ (the development setup).
"""

from __future__ import annotations

import re
from pathlib import Path

PYTHON_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PYTHON_DIR / "Data"
REFERENCE_DIR = PYTHON_DIR.parent / "REFERENCE"

MOXON = ("https://raw.githubusercontent.com/markmoxon/revs-source-code-bbc-micro/"
         "81ee59f5a1a4527b9fcd5ea3b2240a086216ebe4/")
JSBEEB = ("https://raw.githubusercontent.com/mattgodbolt/jsbeeb/"
          "7bc75a1bd4225de948b9eb9ecc3462a50c9346fe/")

# Downloaded files: name in Data/ -> (url, sha256)
DOWNLOADS = {
    "Revs2.bin": (MOXON + "4-reference-binaries/acornsoft/Revs2.bin",
                  "13b9593b0fba171095d718c2e422a5f005a844a7aeb9e8e47e27e6e2b4799cc6"),
    "Silverstone.bin": (MOXON + "4-reference-binaries/acornsoft/Silverstone.bin",
                        "4f2ad3d23bbedd066dcc9e3a376eeb02352cdb5b2bcfd710c7097d0e66715f36"),
    # The Revs+ tracks (the same files as in Revs 4 Tracks and the Superior
    # release) and the Revs+ loading screen
    "BrandsHatch.bin": (MOXON + "4-reference-binaries/revsplus/BrandsHatch.bin",
                        "3bd1d6bc95f9bd358ded4e9711b87f0b355ebcecac6e66e1b35cb4f951ab9777"),
    "DoningtonPark.bin": (MOXON + "4-reference-binaries/revsplus/DoningtonPark.bin",
                          "af35d5d2237d725d3e2f48eba6548ee8779244f2b60abe02d8eba7972d6c0139"),
    "Nurburgring.bin": (MOXON + "4-reference-binaries/revsplus/Nurburgring.bin",
                        "09f0c97123e96df5c778a3fa53a4673d0af036c14a941dcbe3a531001fe15dba"),
    "OultonPark.bin": (MOXON + "4-reference-binaries/revsplus/OultonPark.bin",
                       "d6eee806fb856b1742c0690dc3dcce206503192ce383b9fe0d4fd709831f883a"),
    "Snetterton.bin": (MOXON + "4-reference-binaries/revsplus/Snetterton.bin",
                       "d7014af604833a0dabd33e765db2c1e43ebe7af112a7d7a2e5090a83b5c86ba4"),
    "PLUSCRN.bin": (MOXON + "1-source-files/images/%24.PLUSCRN.bin",
                    "d3eef773a8a8deb04b83d207fe08be6fb77afd80d7da8ae62fd8ba1820eebdea"),
}
# Fetched only to build the fonts from (not kept)
FONT_SOURCES = {
    "os.rom": (JSBEEB + "public/roms/os.rom",
               "2d9fea69017864f6962704481829f95fee08446c8c3a13826d5d4e44000ac9de"),
    "teletext_data.js": (JSBEEB + "src/teletext_data.js",
                         "e9eeee7822ff6083f7ec19a5c62d498f9d3005eef1abde664b85fd8099a1572a"),
}
# Built files: name in Data/ -> sha256
FONTS = {
    "mos_font.bin": "593944439d6fcef5c1dab4b0ae18d40c02667894b2e979af9b17c49121a51a6e",
    "teletext_font.bin": "c0d271eda351a0744a8c8bbd6a0832ad6a705ee755857f48f6f0b3798e3117a6",
}
ALL_FILES = (*DOWNLOADS, *FONTS)


def mos_font(rom: bytes) -> bytes:
    """The MOS 1.20 character definitions (ASCII 32-127, 8 bytes each) that
    OSWORD 10 returns: the first 768 bytes of the OS ROM."""
    assert len(rom) == 16384
    return rom[:768]


def teletext_font(js: str) -> bytes:
    """The SAA5050 mode 7 character set (codes 32-127, ten 6-bit rows each)
    from jsbeeb's teletext_data.js."""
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
    return bytes(rows)


def find() -> dict[str, Path] | None:
    """The path of each data file: all from Data/ if it is complete, else all
    from REFERENCE/, else None (run install_data.py)."""
    if all((DATA_DIR / n).is_file() for n in ALL_FILES):
        return {n: DATA_DIR / n for n in ALL_FILES}
    src = REFERENCE_DIR / "revs-source-code-bbc-micro"
    ref = {n: src / "4-reference-binaries" / ("acornsoft" if n in ("Revs2.bin", "Silverstone.bin")
                                              else "revsplus") / n for n in DOWNLOADS}
    ref["PLUSCRN.bin"] = src / "1-source-files" / "images" / "$.PLUSCRN.bin"
    ref |= {n: REFERENCE_DIR / "fonts" / n for n in FONTS}
    if all(p.is_file() for p in ref.values()):
        return ref
    return None
