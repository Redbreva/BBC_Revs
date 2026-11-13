//! Category: Sound.
//! Transliterated from `PYTHON/revs/game/sound.py`.

#![allow(non_snake_case)]

use crate::state::GameState;
use crate::symbols::{self as S, envelopeData, soundBuffer, soundData, volumeLevel, xStoreSound};

/// `CLC : ADC #offset`, leaving `C` and `V` as the 6502 does.
#[inline]
fn add_offset(g: &mut GameState, a: u8, offset: u8) -> u8 {
    let total = (a as u16) + (offset as u16);
    g.c = (total >> 8) != 0;
    g.v = ((!(a ^ offset) & (a ^ (total as u8))) & 0x80) != 0;
    (total & 0xFF) as u8
}

/// Make sound `A` at the current volume level (`MakeSound-3`).
pub fn MakeSound_minus3(g: &mut GameState) {
    g.y = g.m[volumeLevel];
    MakeSound(g);
}

/// Make a sound (`A` = sound number 0..4, `Y` = volume/envelope). Preserves `X`.
pub fn MakeSound(g: &mut GameState) {
    g.m[xStoreSound] = g.x;
    let index = add_offset(g, g.a << 3, (soundData & 0xFF) as u8);
    let block = (soundData & 0xFF00) + (index as usize);
    g.m[block + 2] = g.y;
    let channel = (g.m[block] & 3) as usize;
    g.m[soundBuffer + channel] = 7;
    g.a = 7; // OSWORD 7 = SOUND
    g.x = (block & 0xFF) as u8;
    MakeSoundEnvelope(g);
}

/// Define sound envelope `A` (`0` = the only envelope). `X` is preserved.
pub fn DefineEnvelope(g: &mut GameState) {
    g.m[xStoreSound] = g.x;
    g.x = add_offset(g, g.a, (envelopeData & 0xFF) as u8);
    g.a = 8; // OSWORD 8 = ENVELOPE
    MakeSoundEnvelope(g);
}

/// Call `OSWORD A` (`7` = make sound, `8` = define envelope) on the block at `X`
/// in the `soundData` page, then restore `X` from `xStoreSound`.
pub fn MakeSoundEnvelope(g: &mut GameState) {
    g.y = (soundData >> 8) as u8;
    g.osword();
    let xs = g.m[xStoreSound];
    g.nz(xs);
    g.x = xs;
}

/// Flush sound channel `X`'s buffer (`0..3`), if it has anything in it.
/// `A` and `X` are preserved.
pub fn FlushSoundBuffer(g: &mut GameState) {
    let a = g.a;
    let x = g.x as usize;
    if g.m[soundBuffer + x] != 0 {
        g.m[soundBuffer + x] = 0;
        g.x |= 4; // channels 0-3 are MOS buffers 4-7
        g.a = 21; // OSBYTE 21 = flush buffer X
        g.osbyte();
        g.x &= 0xFB;
    }
    g.a = g.nz(a);
}

/// Flush all four sound channel buffers.
pub fn FlushSoundBuffers(g: &mut GameState) {
    for x in [3u8, 2, 1, 0] {
        g.x = x;
        FlushSoundBuffer(g);
    }
    g.x = g.nz(0xFF);
}

/// Make the engine and tyre sounds.
pub fn MakeDrivingSounds(g: &mut GameState) {
    let squeal = g.m[S::tyreSqueal] | g.m[S::tyreSqueal + 1];
    g.a = g.nz(squeal);
    if g.n {
        let a = g.sheila(0x68);
        g.a = a;
        g.cmp(a, 63);
        if !g.c {
            g.c = false;
            g.m[soundData + 28] = g.adc(a & 3, 130);
            g.a = 3;
            g.y = 1;
            MakeSound(g);
        }
    }

    let mut x = g.m[S::soundRevCount];
    let target = g.m[S::soundRevTarget];
    g.cmp(x, target);
    if g.z {
        g.x = x;
        return;
    }
    x = if g.c { g.dec(x) } else { g.inc(x) };
    g.m[S::soundRevCount] = x;
    g.x = x;
    g.cmp(x, 28);
    if !g.c {
        FlushSoundBuffers(g);
        return;
    }

    g.c = true;
    let mut a = g.sbc(x, 92);
    if !g.c {
        g.a = 0;
        MakeSound_minus3(g);
        g.c = false;
        a = g.adc(a, 187);
        g.y = g.nz(0);
    } else {
        g.a = a;
        g.x = 0;
        FlushSoundBuffer(g);
        g.y = g.m[volumeLevel];
    }
    g.m[soundData + 12] = a;
    g.a = 1;
    MakeSound(g);

    let vol = g.nz(g.m[volumeLevel]);
    g.y = vol;
    if g.y != 0 {
        g.c = true;
        let rev = g.m[S::soundRevCount];
        let pitch = g.sbc(rev, 64);
        if g.c {
            g.m[soundData + 20] = pitch;
        } else {
            g.y = g.nz(0);
        }
    }
    g.a = 2;
    MakeSound(g);
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::state::MosEvent;

    #[test]
    fn test_flush_sound_buffers() {
        let mut g = GameState::new();
        g.record_mos = true;
        g.m[soundBuffer + 1] = 7;
        g.m[soundBuffer + 3] = 7;
        FlushSoundBuffers(&mut g);
        assert_eq!(g.x, 0xFF);
        assert_eq!(g.m[soundBuffer + 1], 0);
        assert_eq!(g.m[soundBuffer + 3], 0);
        assert_eq!(
            g.mos_log,
            vec![
                MosEvent::Osbyte { a: 21, x: 7, y: 0 },
                MosEvent::Osbyte { a: 21, x: 5, y: 0 },
            ]
        );
    }

    #[test]
    fn test_make_sound_and_define_envelope() {
        let mut g = GameState::new();
        g.record_mos = true;
        g.m[soundData] = 2; // channel 2
        g.a = 0;
        g.x = 0x42;
        g.y = 0xF1;
        MakeSound(&mut g);
        assert_eq!(g.x, 0x42);
        assert_eq!(g.m[soundData + 2], 0xF1);
        assert_eq!(g.m[soundBuffer + 2], 7);
        assert!(matches!(g.mos_log[0], MosEvent::Osword { a: 7, .. }));

        g.a = 0;
        DefineEnvelope(&mut g);
        assert_eq!(g.x, 0x42);
        assert!(matches!(g.mos_log[1], MosEvent::Osword { a: 8, .. }));
    }
}

