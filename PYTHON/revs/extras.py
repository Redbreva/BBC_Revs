"""
Changes made after release 1.00 that alter how the game behaves.

Each is a switch, off by default, so tools/verify.py and tools/native_check.py
still prove the exact 1.00 behaviour; main.py turns them on for play.
"""

from . import symbols as S

# RETURN does what SPACE does at the "press SPACE" prompts and in the menus
# (WaitForSpaceReturn, GetMenuOption). Where a prompt gives RETURN its own
# meaning (bit 7 of A in WaitForSpaceReturn) it keeps it, and typed input
# still ends with RETURN.
RETURN_AS_SPACE = False

# Computer assisted steering (CAS), from the Superior Software release and
# Revs+ (SHIFT-f6 on, SHIFT-f3 off; a small mark on the rev counter shows it
# is on). With this switch on, ProcessDrivingKeys follows the Revs+ steering
# code, which also centres the wheel a little differently even with CAS off
# (no faster than the wheel is turned), MainDrivingLoop checks the two extra
# SHIFT keys, and apply() puts in the Revs+ key tables (see CAS_TABLES).
# Proved against the Revs+ original by tools/verify_cas.py.
CAS = False

# The Revs+ bytes where its key tables differ from the Acornsoft release's:
# configKeys gains the settings for SHIFT-f3 and SHIFT-f6, menuKeysSup (the
# menu keys) follows it, and shiftedKeys gains f3 and f6 where the Acornsoft
# release keeps menuKeys
CAS_TABLES = {
    0x39DE: bytes([0x04, 0x84, 0x9D, 0xCF, 0xCE, 0xEE]),   # configKeys+10, menuKeysSup
    0x3DEC: bytes([0x8C, 0x8A]),                           # shiftedKeys+10
}
MENU_KEYS_SUP = 0x39E0


def apply(mc) -> None:
    """Put in the memory changes the switches need, straight after loading
    the game (these tables are loaded where they are used)."""
    if CAS:
        for addr, data in CAS_TABLES.items():
            mc.mem[addr:addr + len(data)] = data


def menu_keys() -> int:
    """Where GetMenuOption finds its keys."""
    return MENU_KEYS_SUP if CAS else S.menuKeys

# The Revs+ drift change (SetPlayerDriftSup, in MovePlayerOnTrack): a slide is
# not recorded as drift in the first three segments of a track section.
# Taken with the extra tracks, which were tuned with it. Proved against the
# Revs+ original by tools/verify_cas.py.
REVSPLUS_DRIFT = False
