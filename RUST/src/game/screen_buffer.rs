//! Category: Screen buffer.
//! Transliterated from `PYTHON/revs/game/screen_buffer.py`.

#![allow(non_snake_case)]

use crate::picture::in_bitmap;
use crate::state::GameState;
use crate::symbols::{self as S, backgroundColour, dashDataOffset, P, Q, R, T, U, UU, V};

#[inline]
fn ptr(m: &[u8; 65536], zp: usize) -> usize {
    (m[zp] as usize) | ((m[zp + 1] as usize) << 8)
}

/// Return `C` set if offset `Y` in dash data block `UU` points to dash data
/// (`Y != dashDataOffset[UU]`), clear if not. `A` and `X` preserved.
pub fn CheckDashData(g: &mut GameState) {
    g.m[T] = g.a;
    g.m[U] = g.x;
    let x = g.m[UU] as usize;
    let y = g.nz(g.y);
    let ddo = g.m[dashDataOffset + x];
    g.cmp(y, ddo);
    if g.z {
        g.c = false;
    }
    g.a = g.nz(g.m[T]);
    g.x = g.nz(g.m[U]);
}

/// Copy the 41 dash data blocks from the game code to screen memory
/// (`A` bit 7 clear) or back again (bit 7 set).
pub fn CopyDashData(g: &mut GameState) {
    g.m[T] = g.a;
    let values = if (g.a & 0x80) != 0 {
        g.cv.carried()
    } else {
        std::collections::HashMap::new()
    };
    for x in [3usize, 2, 1, 0] {
        let v = g.m[S::dashDataAddress + x];
        g.m[P + x] = v;
    }
    let mut x: u8 = 0;
    let mut a: u8;
    let mut y: u8;
    loop {
        y = 79;
        a = g.nz(0);
        g.m[V] = 0;
        loop {
            let tv = g.m[T];
            g.bit(a, tv);
            let run = (ptr(&g.m, R) + y as usize) & 0xFFFF;
            let src_dst_is_scr = in_bitmap(run);
            if !g.n {
                let paddr = (ptr(&g.m, P) + y as usize) & 0xFFFF;
                let byte = g.m[paddr];
                if src_dst_is_scr {
                    g.scr[run] = byte;
                } else {
                    g.m[run] = byte;
                }
            }
            let cur = if src_dst_is_scr { g.scr[run] } else { g.m[run] };
            a = *values.get(&run).unwrap_or(&cur);
            let paddr = (ptr(&g.m, P) + y as usize) & 0xFFFF;
            g.m[paddr] = a;
            let vv = g.m[V];
            g.m[V] = g.inc(vv);
            y = g.dec(y);
            a = y;
            let ddo = g.m[dashDataOffset + x as usize];
            g.cmp(a, ddo);
            if g.z {
                break;
            }
        }
        g.c = true;
        let rv = g.m[R];
        let vv = g.m[V];
        a = g.sbc(rv, vv);
        g.m[R] = a;
        if !g.c {
            let sv = g.m[S::S];
            g.m[S::S] = g.dec(sv);
        }
        g.c = false;
        let pv = g.m[P];
        a = g.adc(pv, 0x80);
        g.m[P] = a;
        if g.c {
            let qv = g.m[Q];
            g.m[Q] = g.inc(qv);
        }
        x = g.inc(x);
        g.cmp(x, 41);
        if g.z {
            break;
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
    if (g.m[T] & 0x80) == 0 {
        g.cv.load_from_mem(&g.m);
    }
}

/// `SetMarker+3` with `A` = the track line of verge buffer entry `X`.
pub fn SetMarker(g: &mut GameState) {
    g.a = g.nz(g.m[S::yVergeRight + g.x as usize]);
    SetMarker_plus3(g);
}

/// `SetMarker+6` with track line `A` and upper limit `Y`.
pub fn SetMarker_plus3(g: &mut GameState) {
    g.m[V] = g.y;
    g.y = g.nz(g.a);
    SetMarker_plus6(g);
}

/// If `blockOffset <= Y < V` and byte `Y` of the dash data block at `(Q P)` is
/// zero, set it to the marker `&AA`. Returns `Y = V`.
pub fn SetMarker_plus6(g: &mut GameState) {
    let y = g.y;
    let vv = g.m[V];
    g.cmp(y, vv);
    if !g.c {
        let bo = g.m[S::blockOffset];
        g.cmp(y, bo);
        if g.c {
            let addr = (ptr(&g.m, P) + y as usize) & 0xFFFF;
            g.a = g.nz(g.m[addr]);
            if g.a == 0 {
                g.a = g.nz(0xAA);
                g.m[addr] = 0xAA;
            }
        }
    }
    g.y = g.nz(g.m[V]);
}

/// Push the verge edges off screen on track lines `0` to `horizonLine`, and
/// clear the background colour of all 80 track lines.
pub fn ResetTrackLines(g: &mut GameState) {
    let mut x = g.m[S::horizonLine];
    loop {
        let xi = x as usize;
        g.m[S::leftVergeStart + xi] = 0x80;
        g.m[S::leftTrackStart + xi] = 0x80;
        g.m[S::rightVergeStart + xi] = 0x80;
        g.m[S::rightGrassStart + xi] = 0x80;
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    x = 79;
    loop {
        g.m[backgroundColour + x as usize] = 0;
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.a = 0;
    g.x = x;
}

/// Set the horizon line's background colour from whether the verges at
/// the horizon are on screen, then propagate background colours down.
pub fn SetBackground(g: &mut GameState) {
    let mut x = g.m[S::horizonListIndex];
    let mut y = g.m[S::horizonLine];
    g.c = false;
    let xl = g.m[S::xVergeLeftHi + x as usize];
    g.adc(xl, 20);
    let mut colour = 0x23u8;
    if g.n {
        g.c = false;
        let xr = g.m[S::xVergeRightHi + x as usize];
        g.adc(xr, 20);
        if !g.n {
            colour = 0x20;
        }
    }
    let mut a = g.nz(colour);
    g.m[backgroundColour + y as usize] = a;
    a = g.nz(0x21);
    y = 79;
    loop {
        x = g.nz(g.m[backgroundColour + y as usize]);
        if x != 0 {
            a = x;
        }
        g.m[backgroundColour + y as usize] = a;
        y = g.dec(y);
        if g.n {
            break;
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
}

fn draw_grass(g: &mut GameState, zp: usize, op: u8) {
    if op == 0x60 {
        return; // RTS: switched off
    }
    assert_eq!(op, 0xE0, "grass routine starts with &{op:02X}");
    g.cmp(g.x, 128);
    if g.z {
        g.cmp(g.y, 44);
        let draw = if !g.c {
            CheckDashData(g);
            g.c
        } else {
            true
        };
        if draw {
            let x = g.nz(g.a);
            g.nz(0xFF);
            let addr = (ptr(&g.m, zp) + g.y as usize) & 0xFFFF;
            g.m[addr] = 0xFF;
            g.a = g.nz(x);
        }
    }
    g.x = g.nz(128);
    g.c = false;
}

/// Draw a green byte on track line `Y` in `(Q P)` if `X == 128` and `Y` has dash data.
pub fn DrawGrassRight(g: &mut GameState) {
    let op = g.cv.grass_right_op;
    draw_grass(g, P, op);
}

/// As `DrawGrassRight`, for the dash data block at `(S R)`.
pub fn DrawGrassLeft(g: &mut GameState) {
    let op = g.cv.grass_left_op;
    draw_grass(g, R, op);
}

/// Return in `A` the colour of the screen-buffer pixel byte on track line `Y`
/// in dash data block `blockNumber`.
pub fn GetColour(g: &mut GameState) {
    let y = g.y;
    let hl = g.m[S::horizonLine];
    g.cmp(y, hl);
    if g.c && !g.z {
        g.a = g.nz(g.m[S::horizonLine]);
        SetMarker_plus3(g);
        g.a = g.nz(g.m[S::colourPalette + 1]);
        return;
    }
    g.m[T] = g.nz(0);
    let mut a = g.nz(g.m[S::blockNumber]);
    let yi = y as usize;
    for table in [S::leftVergeStart, S::leftTrackStart, S::rightVergeStart] {
        let tv = g.m[table + yi];
        g.cmp(a, tv);
        let t = g.m[T];
        g.m[T] = g.rol(t);
    }
    let rgs = g.m[S::rightGrassStart + yi];
    g.cmp(a, rgs);
    let t = g.nz(g.m[T]);
    a = g.rol(t);
    if a != 0 {
        a = g.lsr(a);
        if g.c {
            gcol6(g);
            return;
        }
        a = g.lsr(a);
        if g.c {
            gcol12(g);
            return;
        }
        g.lsr(a);
        if g.c {
            g.a = g.nz(g.m[S::colourPalette]);
            return;
        }
        gcol8(g);
        return;
    }
    let bg = g.nz(g.m[backgroundColour + yi]);
    a = g.nz(bg & 0xEC);
    let mut left = false;
    for value in [0x40u8, 0x88, 0x04] {
        g.cmp(a, value);
        if g.z {
            left = true;
            break;
        }
    }
    if left {
        let bg = g.nz(g.m[backgroundColour + yi]);
        if g.nz(bg & 0x10) != 0 {
            gcol12(g);
        } else {
            gcol8(g);
        }
    } else {
        g.nz(g.m[S::rightGrassStart + yi]);
        if !g.n {
            gcol12(g);
        }
    }
    let yi = g.y as usize;
    let bg = g.nz(g.m[backgroundColour + yi]);
    let x = g.nz(bg & 3);
    g.x = x;
    g.a = g.nz(g.m[S::colourPalette + x as usize]);
}

fn gcol6(g: &mut GameState) {
    g.a = g.nz(g.m[S::colourPalette + 3]);
}

fn gcol8(g: &mut GameState) {
    let vtl = g.m[S::vergeTopLeft];
    g.cmp(g.y, vtl);
    if g.c {
        gcol6(g);
        return;
    }
    let ls = g.nz(g.m[S::leftSegment + g.y as usize]);
    g.x = ls;
    if g.n {
        gcol14(g);
        return;
    }
    SetMarker(g);
    loop {
        let y = g.y;
        let addr = (ptr(&g.m, P) + y as usize) & 0xFFFF;
        g.a = g.nz(g.m[addr]);
        if g.a != 0 {
            break;
        }
        g.a = g.nz(g.m[S::leftTrackStart + y as usize]);
        if !g.n {
            let bn = g.m[S::blockNumber];
            g.cmp(g.a, bn);
            g.y = g.dec(y);
            if g.c {
                continue;
            }
            g.y = g.inc(g.y);
        }
        SetMarker_plus6(g);
        break;
    }
    g.y = g.nz(g.m[V]);
    gcol13(g);
}

fn gcol12(g: &mut GameState) {
    let vtr = g.m[S::vergeTopRight];
    g.cmp(g.y, vtr);
    if g.c {
        gcol6(g);
        return;
    }
    let rs = g.nz(g.m[S::rightSegment + g.y as usize]);
    g.x = rs;
    if g.n {
        gcol14(g);
        return;
    }
    SetMarker(g);
    gcol13(g);
}

fn gcol13(g: &mut GameState) {
    let vdr = g.nz(g.m[S::vergeDataRight - 1 + g.x as usize]);
    let x = g.nz(vdr & 3);
    g.x = x;
    g.a = g.nz(g.m[S::colourPalette + x as usize]);
}

fn gcol14(g: &mut GameState) {
    g.a = g.nz(g.x);
    let x = g.nz(g.a & 0x7F);
    g.a = x;
    g.x = x;
    gcol13(g);
}

/// Fill the track view in the screen buffer with the fence (sky pixels above
/// the horizon, grass below), as when the car crashes into it.
pub fn DrawFence(g: &mut GameState) {
    crate::scene::fence(g);
    g.m[S::playerMoving] = 0;
    g.m[T] = 0;
    g.m[P] = 0;
    let mut x;
    let mut y = g.y;
    let mut a = g.nz((S::dashData >> 8) as u8);
    g.m[Q] = a;
    loop {
        x = g.nz(g.m[T]);
        g.cmp(x, 40);
        if g.z {
            break;
        }
        a = g.nz(g.m[dashDataOffset + x as usize]);
        g.m[U] = a;
        y = 70;
        x = 3;
        loop {
            let hl = g.m[S::horizonLine];
            g.cmp(y, hl);
            a = 0;
            if g.c {
                a = g.nz(g.m[S::fencePixelsSky + x as usize]);
            }
            if !g.c || a == 0 {
                a = g.nz(g.m[S::fencePixelsGrass + x as usize]);
            }
            let paddr = (ptr(&g.m, P) + y as usize) & 0xFFFF;
            g.m[paddr] = a;
            g.m[S::tyreRightEdge + y as usize] = a;
            g.m[S::dashRightEdge + y as usize] = a;
            x = g.dec(x);
            if g.n {
                x = 3;
            }
            y = g.dec(y);
            let uv = g.m[U];
            g.cmp(y, uv);
            if g.z {
                break;
            }
        }
        let tv = g.m[T];
        g.m[T] = g.inc(tv);
        let pv = g.m[P] ^ 0x80;
        a = g.nz(pv);
        g.m[P] = a;
        if !g.n {
            let qv = g.m[Q];
            g.m[Q] = g.inc(qv);
            a = g.m[P];
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
}
