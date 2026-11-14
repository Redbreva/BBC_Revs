//! Changes made after release 1.00 that alter how the game behaves, as the
//! Python game's revs/extras.py. Each is a switch, off by default, so the
//! replay check (`--replay`) still compares with the exact 1.00 behaviour;
//! main.rs turns them on for play.

use std::sync::atomic::{AtomicBool, Ordering};

use crate::symbols as S;

/// RETURN does what SPACE does at the "press SPACE" prompts and in the menus
/// (WaitForSpaceReturn, GetMenuOption). Where a prompt gives RETURN its own
/// meaning (bit 7 of A in WaitForSpaceReturn) it keeps it.
pub static RETURN_AS_SPACE: AtomicBool = AtomicBool::new(false);

/// Computer assisted steering (CAS), from the Superior release and Revs+
/// (SHIFT-f6 on, SHIFT-f3 off; a small mark on the rev counter shows it is
/// on). ProcessDrivingKeys follows the Revs+ steering code (which also
/// centres the wheel no faster than it is turned, CAS or not),
/// MainDrivingLoop checks the two extra SHIFT keys, and `apply` puts in the
/// Revs+ key tables.
pub static CAS: AtomicBool = AtomicBool::new(false);

/// The Revs+ drift change (SetPlayerDriftSup, in MovePlayerOnTrack): a slide
/// is not recorded as drift in the first three segments of a track section.
pub static REVSPLUS_DRIFT: AtomicBool = AtomicBool::new(false);

/// The Revs+ bytes where its key tables differ from the Acornsoft release's:
/// configKeys gains the settings for SHIFT-f3 and SHIFT-f6, menuKeysSup (the
/// menu keys) follows it, and shiftedKeys gains f3 and f6
const CAS_TABLES: [(usize, &[u8]); 2] = [
    (0x39DE, &[0x04, 0x84, 0x9D, 0xCF, 0xCE, 0xEE]), // configKeys+10, menuKeysSup
    (0x3DEC, &[0x8C, 0x8A]),                         // shiftedKeys+10
];
const MENU_KEYS_SUP: usize = 0x39E0;

pub fn return_as_space() -> bool {
    RETURN_AS_SPACE.load(Ordering::Relaxed)
}

pub fn cas() -> bool {
    CAS.load(Ordering::Relaxed)
}

pub fn revsplus_drift() -> bool {
    REVSPLUS_DRIFT.load(Ordering::Relaxed)
}

/// Turn all the switches on or off (on for play).
pub fn set_all(on: bool) {
    RETURN_AS_SPACE.store(on, Ordering::Relaxed);
    CAS.store(on, Ordering::Relaxed);
    REVSPLUS_DRIFT.store(on, Ordering::Relaxed);
}

/// Put in the memory changes the switches need, straight after loading the
/// game (these tables are loaded where they are used).
pub fn apply(m: &mut [u8; 65536]) {
    if cas() {
        for (addr, data) in CAS_TABLES {
            m[addr..addr + data.len()].copy_from_slice(data);
        }
    }
}

/// Where GetMenuOption finds its keys.
pub fn menu_keys() -> usize {
    if cas() {
        MENU_KEYS_SUP
    } else {
        S::menuKeys
    }
}
