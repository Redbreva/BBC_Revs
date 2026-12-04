import Foundation

// Category: Sound.
// Transliterated from `PYTHON/revs/game/sound.py`.



/// `CLC : ADC #offset`, leaving `C` and `V` as the 6502 does.
func add_offset(_ g: GameState, _ a: u8, _ offset: u8) throws -> u8 {
    let total = (as_u16(a)) &+ (as_u16(offset));
    g.c = (total >> 8) != 0;
    g.v = ((~(a ^ offset) & (a ^ (as_u8(total)))) & 0x80) != 0;
    return as_u8((total & 0xFF))
}

/// Make sound `A` at the current volume level (`MakeSound-3`).
func MakeSound_minus3(_ g: GameState) throws {
    g.y = g.m[S.volumeLevel];
    try MakeSound(g);
}

/// Make a sound (`A` = sound number 0..4, `Y` = volume/envelope). Preserves `X`.
func MakeSound(_ g: GameState) throws {
    g.m[S.xStoreSound] = g.x;
    let index = try add_offset(g, g.a << 3, as_u8((S.soundData & 0xFF)));
    let block = (S.soundData & 0xFF00) &+ (as_usize(index));
    g.m[block &+ 2] = g.y;
    let channel = as_usize((g.m[block] & 3));
    g.m[S.soundBuffer &+ channel] = 7;
    g.a = 7; // OSWORD 7 = SOUND
    g.x = as_u8((block & 0xFF));
    try MakeSoundEnvelope(g);
}

/// Define sound envelope `A` (`0` = the only envelope). `X` is preserved.
func DefineEnvelope(_ g: GameState) throws {
    g.m[S.xStoreSound] = g.x;
    g.x = try add_offset(g, g.a, as_u8((S.envelopeData & 0xFF)));
    g.a = 8; // OSWORD 8 = ENVELOPE
    try MakeSoundEnvelope(g);
}

/// Call `OSWORD A` (`7` = make sound, `8` = define envelope) on the block at `X`
/// in the `soundData` page, then restore `X` from `xStoreSound`.
func MakeSoundEnvelope(_ g: GameState) throws {
    g.y = as_u8((S.soundData >> 8));
    g.osword();
    let xs = g.m[S.xStoreSound];
    g.nz(xs);
    g.x = xs;
}

/// Flush sound channel `X`'s buffer (`0..3`), if it has anything in it.
/// `A` and `X` are preserved.
func FlushSoundBuffer(_ g: GameState) throws {
    let a = g.a;
    let x = as_usize(g.x);
    if g.m[S.soundBuffer &+ x] != 0 {
        g.m[S.soundBuffer &+ x] = 0;
        g.x |= 4; // channels 0-3 are MOS buffers 4-7
        g.a = 21; // OSBYTE 21 = flush buffer X
        g.osbyte();
        g.x &= 0xFB;
    }
    g.a = g.nz(a);
}

/// Flush all four sound channel buffers.
func FlushSoundBuffers(_ g: GameState) throws {
    for x in [UInt8(3), 2, 1, 0] {
        g.x = x;
        try FlushSoundBuffer(g);
    }
    g.x = g.nz(0xFF);
}

/// Make the engine and tyre sounds.
func MakeDrivingSounds(_ g: GameState) throws {
    let squeal = g.m[S.tyreSqueal] | g.m[S.tyreSqueal &+ 1];
    g.a = g.nz(squeal);
    if g.n {
        let a = g.sheila(0x68);
        g.a = a;
        g.cmp(a, 63);
        if !g.c {
            g.c = false;
            g.m[S.soundData &+ 28] = g.adc(a & 3, 130);
            g.a = 3;
            g.y = 1;
            try MakeSound(g);
        }
    }

    var x = g.m[S.soundRevCount];
    let target = g.m[S.soundRevTarget];
    g.cmp(x, target);
    if g.z {
        g.x = x;
        return;
    }
    x = (g.c ? g.dec(x) : g.inc(x));
    g.m[S.soundRevCount] = x;
    g.x = x;
    g.cmp(x, 28);
    if !g.c {
        try FlushSoundBuffers(g);
        return;
    }

    g.c = true;
    var a = g.sbc(x, 92);
    if !g.c {
        g.a = 0;
        try MakeSound_minus3(g);
        g.c = false;
        a = g.adc(a, 187);
        g.y = g.nz(0);
    } else {
        g.a = a;
        g.x = 0;
        try FlushSoundBuffer(g);
        g.y = g.m[S.volumeLevel];
    }
    g.m[S.soundData &+ 12] = a;
    g.a = 1;
    try MakeSound(g);

    let vol = g.nz(g.m[S.volumeLevel]);
    g.y = vol;
    if g.y != 0 {
        g.c = true;
        let rev = g.m[S.soundRevCount];
        let pitch = g.sbc(rev, 64);
        if g.c {
            g.m[S.soundData &+ 20] = pitch;
        } else {
            g.y = g.nz(0);
        }
    }
    g.a = 2;
    try MakeSound(g);
}



