"""
Fetch the original game data into PYTHON/Data/.

The game binaries come from Mark Moxon's Revs source repository and the fonts
are built from jsbeeb's copy of the MOS ROM and its SAA5050 character data,
each pinned to one commit. Every file is checked against its SHA-256 (in
revs/gamedata.py) before it is written, so the game always runs on the bytes
the conversion was proved against. Nothing is written unless all of it checks
out. Uses only the Python standard library (and curl, if Python cannot
verify GitHub's certificate).

    python3 install_data.py
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from revs import gamedata  # noqa: E402


class DataError(Exception):
    pass


def _fetch(name: str, url: str, sha: str) -> bytes:
    print(f"  {name:18} {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "revs-data-installer"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
    except OSError as e:
        # A python.org Python on macOS has no CA certificates until its
        # "Install Certificates" script is run: use the system's curl, which
        # uses the system's. The SHA-256 check below vouches for the bytes.
        curl = shutil.which("curl")
        if curl is None:
            raise DataError(f"could not download {name}: {e}") from e
        r = subprocess.run([curl, "-fsSL", "--max-time", "60", url], capture_output=True)
        if r.returncode:
            raise DataError(f"could not download {name}: {e}; curl: "
                            f"{r.stderr.decode(errors='replace').strip()}") from e
        data = r.stdout
    _check(name, data, sha)
    return data


def _check(name: str, data: bytes, sha: str) -> None:
    got = hashlib.sha256(data).hexdigest()
    if got != sha:
        raise DataError(f"{name} is not the expected file (SHA-256 {got}, expected {sha})")


def install(data_dir: Path = gamedata.DATA_DIR) -> None:
    """Download, check and write every data file, or raise DataError."""
    print("Downloading the original game data:")
    files = {n: _fetch(n, url, sha) for n, (url, sha) in gamedata.DOWNLOADS.items()}
    src = {n: _fetch(n, url, sha) for n, (url, sha) in gamedata.FONT_SOURCES.items()}
    files["mos_font.bin"] = gamedata.mos_font(src["os.rom"])
    files["teletext_font.bin"] = gamedata.teletext_font(src["teletext_data.js"].decode("utf-8"))
    for n, sha in gamedata.FONTS.items():
        _check(n, files[n], sha)
    data_dir.mkdir(parents=True, exist_ok=True)
    for n, data in files.items():
        tmp = data_dir / (n + ".part")
        tmp.write_bytes(data)
        tmp.replace(data_dir / n)
    print(f"All {len(files)} files checked and written to {data_dir}")


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else gamedata.DATA_DIR
    try:
        install(out)
    except DataError as e:
        print(f"Failed: {e}\nNothing was installed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
