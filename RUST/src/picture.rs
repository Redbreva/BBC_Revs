//! The picture: the screen bytes the game draws and the BBC displays,
//! kept apart from the game's memory (`GameState::scr` vs `GameState::m`).
//! Transliterated from `PYTHON/revs/picture.py`.

use crate::state::GameState;

pub const BITMAP_BANDS: [(usize, usize); 2] = [(0x5A80, 0x5E40), (0x6700, 0x7B00)];
pub const MODE7_BAND: (usize, usize) = (0x7C00, 0x8000);

#[inline]
pub fn in_bitmap(addr: usize) -> bool {
    (0x5A80..0x5E40).contains(&addr) || (0x6700..0x7B00).contains(&addr)
}

/// Move the BITMAP bands out of `g.m` into `g.scr` and zero them in `g.m`.
pub fn separate(g: &mut GameState) {
    for &(lo, hi) in &BITMAP_BANDS {
        g.scr[lo..hi].copy_from_slice(&g.m[lo..hi]);
        g.m[lo..hi].fill(0);
    }
}

/// Read `size` bytes at `addr` as the BBC holds them: bitmap bands from `g.scr`,
/// everything else from `g.m`.
pub fn read_bytes(g: &GameState, addr: usize, size: usize) -> Vec<u8> {
    (addr..addr + size)
        .map(|a| if in_bitmap(a) { g.scr[a] } else { g.m[a] })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_separate_and_read() {
        let mut g = GameState::new();
        g.m[0x5A80] = 0xAA;
        g.m[0x6000] = 0xBB; // sky row -> stays in m
        g.m[0x6700] = 0xCC;
        separate(&mut g);
        assert_eq!(g.m[0x5A80], 0);
        assert_eq!(g.scr[0x5A80], 0xAA);
        assert_eq!(g.m[0x6000], 0xBB);
        assert_eq!(g.m[0x6700], 0);
        assert_eq!(g.scr[0x6700], 0xCC);
        assert_eq!(read_bytes(&g, 0x5A80, 1), vec![0xAA]);
        assert_eq!(read_bytes(&g, 0x6000, 1), vec![0xBB]);
    }
}

