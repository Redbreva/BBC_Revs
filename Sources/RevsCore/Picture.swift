// The picture: the screen bytes the game draws and the BBC displays, kept
// apart from the game's memory (`g.scr` and `g.m`). RUST/src/picture.rs.

let BITMAP_BANDS: [(Int, Int)] = [(0x5A80, 0x5E40), (0x6700, 0x7B00)]
let MODE7_BAND = (0x7C00, 0x8000)

@inline(__always) func in_bitmap(_ addr: Int) -> Bool {
    (0x5A80 ..< 0x5E40).contains(addr) || (0x6700 ..< 0x7B00).contains(addr)
}

/// Move the bitmap bands out of `g.m` into `g.scr` and zero them in `g.m`.
func separate(_ g: GameState) {
    for (lo, hi) in BITMAP_BANDS {
        g.scr[lo ..< hi] = g.m[lo ..< hi]
        g.m[lo ..< hi] = [UInt8](repeating: 0, count: hi - lo)
    }
}

/// `size` bytes at `addr` as the BBC holds them: bitmap bands from scr, the rest from m.
func read_bytes(_ g: GameState, _ addr: Int, _ size: Int) -> [UInt8] {
    (addr ..< addr + size).map { in_bitmap($0) ? g.scr[$0] : g.m[$0] }
}
