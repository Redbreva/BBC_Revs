#!/usr/bin/env python3
"""
Entry point for Acornsoft REVS (1985 BBC Model B Edition - Silverstone) on macOS.
Originally written by Geoffrey J. Crammond (1985), based on Mark Moxon's annotated
6502 disassembly (https://revs.bbcelite.com/).
"""

import os
import sys

from revs.game import RevsGame


def main() -> None:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    game = RevsGame(base_dir=base_dir)
    game.run()


if __name__ == "__main__":
    main()
