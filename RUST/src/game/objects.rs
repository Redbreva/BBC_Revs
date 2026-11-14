//! Category: Drawing objects (cars, signs and corner markers).
//! Transliterated from `PYTHON/revs/game/objects.py`.

#![allow(non_snake_case)]

use crate::game::drawing::{FillAfterObject, FillInsideObject, ScaleObject};
use crate::game::drivers::GetPositionBehind;
use crate::game::screen_buffer::GetColour;
use crate::state::GameState;
use crate::symbols::{self as S, I, J, L, P, Q, T, W};

fn half_edge(g: &mut GameState, value: u8) -> u8 {
    g.a = g.nz(value);
    if g.n {
        g.c = true;
        g.a = g.ror(g.a);
        g.a = g.adc(g.a, 0);
    } else {
        g.a = g.lsr(g.a);
    }
    g.c = false;
    let xpc = g.m[S::xPixelCoord];
    g.adc(g.a, xpc)
}

fn draw29(g: &mut GameState) {
    let pbn = g.nz(g.m[S::prevBlockNumber]);
    g.a = pbn;
    g.cmp(pbn, 40);
    if g.c {
        g.a = g.nz(0xFF);
        g.m[S::prevBlockNumber] = g.a;
    }
    draw30(g);
}

fn draw30(g: &mut GameState) {
    let bn = g.nz(g.m[S::blockNumber]);
    g.c = false;
    let pbn = g.m[S::prevBlockNumber];
    g.a = g.sbc(bn, pbn);
    if g.z || g.n {
        return;
    }
    g.x = g.nz(g.a);
    g.jsr(FillInsideObject);
}

#[inline]
fn ptr(g: &GameState) -> usize {
    (g.m[P] as usize) | ((g.m[Q] as usize) << 8)
}

/// Draw one edge of an object part into the screen buffer (`Y`: `0` extra edge,
/// `1` left edge, `2` right edge), with fill colour from `A`.
pub fn DrawObjectEdge(g: &mut GameState) {
    g.m[J] = g.y;
    let roe = g.nz(g.m[S::rightOfEdge]);
    g.x = roe;
    g.m[S::leftOfEdge] = roe;
    g.x = g.nz(g.a & 3);
    let pal = g.nz(g.m[S::objectPalette + g.x as usize]);
    g.m[S::rightOfEdge] = pal;
    let bn = g.nz(g.m[S::blockNumber]);
    g.m[S::prevBlockNumber] = bn;
    let cd = g.nz(g.m[S::colourData] & 0b0000_1100);
    let cd1 = g.lsr(cd);
    g.a = g.lsr(cd1);
    g.x = g.nz(g.a);
    let ep = g.nz(g.m[S::objectPalette + g.x as usize]);
    g.m[S::edgePixel] = ep;
    g.a = g.nz(0);
    g.m[P] = 0;
    g.cmp(g.y, 1);
    let work_out_next = if g.z {
        let te = g.m[S::thisEdge];
        let he = half_edge(g, te);
        g.m[S::thisEdge] = he;
        let s1 = g.lsr(he);
        let b = g.lsr(s1);
        g.m[S::blockNumber] = b;
        g.a = b;
        true
    } else {
        let nbn = g.nz(g.m[S::nextBlockNumber]);
        g.m[S::blockNumber] = nbn;
        let nec = g.nz(g.m[S::nextEdgeCoord]);
        g.m[S::thisEdge] = nec;
        g.a = nec;
        g.cmp(g.y, 0);
        g.z
    };
    if work_out_next {
        let ne = g.m[S::nextEdge];
        let he = half_edge(g, ne);
        g.m[S::nextEdgeCoord] = he;
        let s1 = g.lsr(he);
        let nb = g.lsr(s1);
        g.m[S::nextBlockNumber] = nb;
        g.a = nb;
    }

    g.a = g.nz(g.m[S::blockNumber]);
    g.cmp(g.a, 20);
    let tv = g.m[T];
    g.m[T] = g.rol(tv);
    g.a = g.lsr(g.a);
    let pv = g.m[P];
    g.m[P] = g.ror(pv);
    g.c = false;
    g.a = g.adc(g.a, (S::dashData >> 8) as u8);
    g.m[Q] = g.a;
    g.a = g.nz(g.m[P]);
    g.cv.object_fill_block = (g.a as u16) | ((g.m[Q] as u16) << 8);
    g.x = g.nz(g.m[S::blockNumber]);
    g.cmp(g.x, 40);
    if g.c {
        draw32(g);
        return;
    }
    g.a = g.nz(g.m[S::bottomTrackLine]);
    let ddo = g.m[S::dashDataOffset + g.x as usize];
    g.cmp(g.a, ddo);
    if !g.c {
        g.a = g.nz(g.m[S::dashDataOffset + g.x as usize]);
    }
    g.m[S::blockOffset] = g.a;
    let ttl = g.m[S::topTrackLine];
    g.cmp(g.a, ttl);
    if g.c {
        g.cmp(g.y, 1);
        if g.z {
            return;
        }
        draw29(g);
        return;
    }

    g.a = g.nz(g.m[S::colourData] & 0b0001_0000);
    if !g.z {
        g.a = g.nz(g.y);
        if !g.z {
            let xt = g.nz(g.a ^ g.m[T]);
            g.a = g.nz(xt & 1);
            if !g.z {
                g.a = g.nz(g.m[S::colourData] & 0b0000_0011);
                g.x = g.nz(g.a);
                g.a = g.nz(g.m[S::objectPalette + g.x as usize]);
                g.m[S::edgePixel] = g.a;
            }
        }
    }
    g.a = g.nz(g.m[S::thisEdge] & 3);
    g.x = g.nz(g.a);
    let ymask = g.nz(g.m[S::yLookupLo + 8 + g.x as usize] ^ 0xFF);
    g.a = g.nz(ymask & g.m[S::edgePixel]);
    g.m[S::edgePixel] = g.a;
    g.cmp(g.y, 1);
    if !g.c {
        let ptl = g.nz(g.m[S::pixelsToLeft + g.x as usize] & g.m[S::leftOfEdge]);
        g.m[T] = ptl;
        let per = g.nz(g.m[S::rightOfEdge] & g.m[S::pixelsEdgeRight + g.x as usize]);
        let or_t = g.nz(per | g.m[T]);
        let masked = g.nz(or_t & g.m[S::yLookupLo + 8 + g.x as usize]);
        g.a = g.nz(masked | g.m[S::edgePixel]);
        g.m[I] = g.a;
        g.a = g.nz(g.m[S::prevEdgeInByte]);
        if !g.z {
            g.a = g.nz(0);
            g.m[S::prevEdgeInByte] = 0;
            g.a = g.nz(g.m[S::edgePixelMask]);
            g.m[L] = g.a;
            let inv = g.nz(g.a ^ 0xFF);
            g.a = g.nz(inv & g.m[I]);
            draw17(g);
            return;
        }
        g.x = g.nz(g.m[S::blockNumber]);
        let nbn = g.m[S::nextBlockNumber];
        g.cmp(g.x, nbn);
        if g.z {
            g.a = g.nz(g.m[I]);
            g.m[S::rightOfEdge] = g.a;
            draw29(g);
            return;
        }
        g.a = g.nz(g.m[I]);
        if g.z {
            g.a = g.nz(0x55);
        }
        g.y = g.nz(g.m[S::topTrackLine]);
        DrawEdge(g);
        return;
    }
    if g.z {
        g.a = g.nz(g.m[S::pixelsToLeft + g.x as usize]);
        g.m[L] = g.a;
        let inv = g.nz(g.a ^ 0xFF);
        let m1 = g.nz(inv & g.m[S::rightOfEdge]);
        let m2 = g.nz(m1 & g.m[S::yLookupLo + 8 + g.x as usize]);
        g.a = g.nz(m2 | g.m[S::edgePixel]);
        draw17(g);
        return;
    }
    g.a = g.nz(g.m[S::edgePixelMask] | g.m[S::pixelsToRight + g.x as usize]);
    g.m[L] = g.a;
    let inv = g.nz(g.a ^ 0xFF);
    let m1 = g.nz(inv & g.m[S::leftOfEdge]);
    let m2 = g.nz(m1 & g.m[S::yLookupLo + 8 + g.x as usize]);
    g.a = g.nz(m2 | g.m[S::edgePixel]);
    draw19(g);
}

fn draw17(g: &mut GameState) {
    g.x = g.nz(g.m[S::blockNumber]);
    let nbn = g.m[S::nextBlockNumber];
    g.cmp(g.x, nbn);
    if !g.z {
        draw19(g);
        return;
    }
    g.m[S::rightOfEdge] = g.a;
    g.a = g.nz(g.m[L]);
    g.m[S::edgePixelMask] = g.a;
    let peib = g.m[S::prevEdgeInByte];
    g.m[S::prevEdgeInByte] = g.ror(peib);
}

fn draw19(g: &mut GameState) {
    g.m[I] = g.a;
    if g.z {
        g.a = g.nz(0x55);
    }
    g.m[S::WW] = g.a;
    g.a = g.nz(0);
    g.m[S::edgePixelMask] = 0;
    g.y = g.nz(g.m[S::blockOffset]);
    let base = ptr(g);
    g.a = g.nz(g.m[(base + g.y as usize) & 0xFFFF]);
    g.m[W] = g.a;
    g.a = g.nz(0xAA);
    g.m[(base + g.y as usize) & 0xFFFF] = g.a;
    g.y = g.nz(g.m[S::topTrackLine]);

    #[derive(Clone, Copy, PartialEq)]
    enum Step {
        Draw21,
        Draw24,
        Draw25,
        Draw28,
    }
    let mut step = Step::Draw24;
    loop {
        if step == Step::Draw21 {
            g.cmp(g.a, 0x55);
            if g.z {
                g.a = g.nz(0);
            }
            let al = g.nz(g.a & g.m[L]);
            g.a = g.nz(al | g.m[I]);
            if g.z {
                g.a = g.nz(0x55);
            }
            g.m[(base + g.y as usize) & 0xFFFF] = g.a;
            g.y = g.dec(g.y);
            step = Step::Draw24;
        }
        if step == Step::Draw24 {
            g.a = g.nz(g.m[(base + g.y as usize) & 0xFFFF]);
            step = if g.a != 0 { Step::Draw28 } else { Step::Draw25 };
        }
        if step == Step::Draw25 {
            g.jsr(GetColour);
            let al = g.nz(g.a & g.m[L]);
            g.a = g.nz(al | g.m[I]);
            if g.z {
                g.a = g.nz(0x55);
            }
            loop {
                g.m[(base + g.y as usize) & 0xFFFF] = g.a;
                g.y = g.dec(g.y);
                let ldx = g.cv.object_fill_block as usize;
                g.x = g.nz(g.m[(ldx + g.y as usize) & 0xFFFF]);
                if !g.z {
                    break;
                }
            }
            g.a = g.nz(g.x);
            step = Step::Draw28;
        }
        if step == Step::Draw28 {
            g.cmp(g.a, 0xAA);
            if !g.z {
                step = Step::Draw21;
                continue;
            }
            g.a = g.nz(0);
            g.m[(base + g.y as usize) & 0xFFFF] = g.a;
            let bo = g.m[S::blockOffset];
            g.cmp(g.y, bo);
            if !g.z {
                step = Step::Draw25;
                continue;
            }
            break;
        }
    }
    g.a = g.nz(g.m[W]);
    g.m[(base + g.y as usize) & 0xFFFF] = g.a;
    g.x = g.nz(g.m[J]);
    g.cmp(g.x, 1);
    if g.z {
        return;
    }
    let bn = g.m[S::blockNumber];
    g.m[S::blockNumber] = g.inc(bn);
    g.jsr(FillAfterObject);
    let bn = g.m[S::blockNumber];
    g.m[S::blockNumber] = g.dec(bn);
    draw29(g);
}

fn draw32(g: &mut GameState) {
    g.y = g.nz(g.m[J]);
    g.cmp(g.y, 1);
    if g.z {
        return;
    }
    g.a = g.nz(g.m[S::prevBlockNumber]);
    g.cmp(g.a, 40);
    if g.c {
        return;
    }
    g.a = g.nz(40);
    g.m[S::blockNumber] = g.a;
    draw30(g);
}

/// Draw the edge byte `A` down the dash data block at `(Q P)` from track
/// line `Y` to `blockOffset`, overwriting what is there.
pub fn DrawEdge(g: &mut GameState) {
    let base = ptr(g);
    loop {
        let bo = g.m[S::blockOffset];
        g.cmp(g.y, bo);
        if g.z {
            break;
        }
        g.m[(base + g.y as usize) & 0xFFFF] = g.a;
        g.y = g.dec(g.y);
    }
    draw29(g);
}

/// Draw the scaled object whose parts start at index `MM` into the screen buffer.
pub fn DrawObjectEdges(g: &mut GameState) {
    g.y = g.nz(g.m[S::MM]);
    #[derive(Clone, Copy, PartialEq)]
    enum Step {
        Drob1,
        Drob5,
        Drob6,
        Drob9,
        Drob10,
    }
    let mut step = Step::Drob1;
    loop {
        if step == Step::Drob1 {
            g.a = g.nz(g.m[S::colourPalette]);
            g.m[S::rightOfEdge] = g.a;
            g.a = g.nz(0);
            g.m[S::prevEdgeInByte] = 0;
            g.m[S::edgePixelMask] = 0;
            g.x = g.nz(g.m[S::objectTop + g.y as usize]);
            g.c = false;
            let ss = g.nz(g.m[S::scaledScaffold + g.x as usize]);
            let ypc = g.m[S::yPixelCoord];
            g.a = g.adc(ss, ypc);
            if g.n {
                step = Step::Drob9;
                continue;
            }
            g.cmp(g.a, 80);
            if g.c {
                g.a = g.nz(79);
            }
            g.m[S::topTrackLine] = g.a;
            g.x = g.nz(g.m[S::objectBottom + g.y as usize]);
            g.c = false;
            let ss_b = g.nz(g.m[S::scaledScaffold + g.x as usize]);
            let ypc = g.m[S::yPixelCoord];
            g.a = g.adc(ss_b, ypc);
            let mut low = g.n;
            if !low {
                let ltl = g.m[S::lowestTrackLine];
                g.cmp(g.a, ltl);
                low = !g.c;
            }
            if low {
                g.a = g.nz(g.m[S::lowestTrackLine]);
            }
            let ttl = g.m[S::topTrackLine];
            g.cmp(g.a, ttl);
            if g.c {
                step = Step::Drob9;
                continue;
            }
            g.m[S::bottomTrackLine] = g.a;
            g.x = g.nz(g.m[S::objectLeft + g.y as usize]);
            g.a = g.nz(g.m[S::scaledScaffold + g.x as usize]);
            g.m[S::thisEdge] = g.a;
            g.x = g.nz(g.m[S::objectRight + g.y as usize]);
            g.a = g.nz(g.m[S::scaledScaffold + g.x as usize]);
            g.m[S::nextEdge] = g.a;
            g.a = g.nz(g.m[S::objectColour + g.y as usize]);
            g.m[S::colourData] = g.a;
            g.m[S::thisObjectIndex] = g.y;
            crate::scene::object_part(g);
            g.y = g.nz(1);
            g.jsr(DrawObjectEdge);
            step = Step::Drob5;
        }
        if step == Step::Drob5 {
            let cd = g.m[S::colourData];
            g.bit(g.a, cd);
            if g.n {
                step = Step::Drob10;
            } else {
                g.a = g.nz(0);
                g.y = g.nz(2);
                g.jsr(DrawObjectEdge);
                let cd = g.m[S::colourData];
                g.bit(g.a, cd);
                if g.v {
                    return;
                }
                g.y = g.nz(g.m[S::thisObjectIndex]);
                step = Step::Drob6;
            }
        }
        if step == Step::Drob6 {
            g.y = g.inc(g.y);
            step = Step::Drob1;
            continue;
        }
        if step == Step::Drob9 {
            g.a = g.nz(g.m[S::objectColour + g.y as usize]);
            if g.n {
                g.a = g.nz(g.a & 0b0100_0000);
                if !g.z {
                    return;
                }
                g.y = g.inc(g.y);
                continue;
            }
            g.a = g.nz(g.a & 0b0100_0000);
            if !g.z {
                return;
            }
            step = Step::Drob6;
            continue;
        }
        if step == Step::Drob10 {
            let toi = g.nz(g.m[S::thisObjectIndex]);
            g.y = g.inc(toi);
            g.m[S::thisObjectIndex] = g.y;
            g.x = g.nz(g.m[S::objectLeft + g.y as usize]);
            g.a = g.nz(g.m[S::scaledScaffold + g.x as usize]);
            g.m[S::nextEdge] = g.a;
            g.a = g.nz(g.m[S::objectRight + g.y as usize]);
            g.m[S::colourData] = g.a;
            crate::scene::object_extra_edge(g);
            g.y = g.nz(0);
            g.jsr(DrawObjectEdge);
            g.y = g.nz(g.m[S::thisObjectIndex]);
            g.x = g.nz(g.m[S::objectTop + g.y as usize]);
            g.a = g.nz(g.m[S::scaledScaffold + g.x as usize]);
            g.m[S::nextEdge] = g.a;
            g.a = g.nz(g.m[S::objectColour + g.y as usize]);
            g.m[S::colourData] = g.a;
            crate::scene::object_extra_edge(g);
            g.y = g.nz(0);
            g.jsr(DrawObjectEdge);
            step = Step::Drob5;
        }
    }
}

/// Draw object type `objectType` (`X` = object/driver number) into the screen buffer.
pub fn DrawObject(g: &mut GameState) {
    crate::scene::drawn_object(g);
    g.m[T] = g.x;
    g.x = g.nz(3);
    loop {
        g.a = g.nz(g.m[S::colourPalette + g.x as usize]);
        g.m[S::objectPalette + g.x as usize] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.a = g.nz(0b1111_0000);
    g.m[S::colourPalette + 2] = g.a;
    g.a = g.nz(g.m[T]);
    g.cmp(g.a, 23);
    if !g.z {
        g.cmp(g.a, 20);
        if g.c {
            g.x = g.nz(g.m[S::positionAhead]);
            g.a = g.nz(g.m[S::driversInOrder + g.x as usize]);
        }
        g.x = g.nz(g.a & 3);
        g.a = g.nz(g.m[S::colourPalette + g.x as usize]);
        g.m[S::objectPalette + 1] = g.a;
    }
    g.x = g.nz(0);
    g.m[S::scaleDown] = 0;
    g.a = g.nz(g.m[S::scaleUp]);
    let htw = g.m[S::horizonTrackWidth];
    g.cmp(g.a, htw);
    if !g.c {
        if g.code(S::dobj4 - 2) == 0xA2 {
            g.x = g.nz(g.cv.object_horizon_line);
        } else {
            g.x = g.nz(g.m[S::horizonLine]);
        }
    }
    g.m[S::lowestTrackLine] = g.x;
    g.cmp(g.a, 64);
    if !g.c {
        let a1 = g.asl(g.a);
        g.a = g.asl(a1);
        g.m[S::scaleUp] = g.a;
        g.a = g.nz(2);
        g.m[S::scaleDown] = g.a;
    }
    g.x = g.nz(g.m[S::objectType]);
    g.cmp(g.x, 10);
    if g.c {
        g.x = g.nz(9);
    }
    loop {
        g.m[S::thisObjectType] = g.x;
        let xi = g.x as usize;
        g.a = g.nz(g.m[S::scaffoldIndex + xi]);
        g.m[S::QQ] = g.a;
        g.a = g.nz(g.m[S::scaffoldIndex + 1 + xi]);
        g.m[S::II] = g.a;
        g.a = g.nz(g.m[S::objectIndex + xi]);
        g.m[S::MM] = g.a;
        g.jsr(ScaleObject);
        if g.c {
            return;
        }
        g.jsr(DrawObjectEdges);
        g.x = g.nz(g.m[S::objectType]);
        g.a = g.nz(g.m[S::thisObjectType]);
        g.cmp(g.a, 9);
        if !g.z {
            return;
        }
        g.a = g.nz(g.m[S::directionFacing]);
        if g.n {
            return;
        }
    }
}

/// Draw the car in race position `X` (falls into `DrawCarOrSign`).
pub fn DrawCarInPosition(g: &mut GameState) {
    g.m[S::xStoreDraw] = g.x;
    g.a = g.nz(g.m[S::driversInOrder + g.x as usize]);
    g.x = g.nz(g.a);
    DrawCarOrSign(g);
}

/// Draw object `X` if it is visible and within the field of view. `X` is restored from `xStoreDraw`.
pub fn DrawCarOrSign(g: &mut GameState) {
    g.a = g.nz(g.m[S::objectStatus + g.x as usize]);
    if !g.n {
        g.a = g.nz(g.a & 0b0000_1111);
        g.m[S::objectType] = g.a;
        g.c = true;
        let oyl = g.m[S::objYawAngleLo + g.x as usize];
        let pyl = g.m[S::playerYawAngleLo];
        g.m[T] = g.sbc(oyl, pyl);
        let oyh = g.m[S::objYawAngleHi + g.x as usize];
        let pyh = g.m[S::playerYawAngleHi];
        g.a = g.sbc(oyh, pyh);
        let visible = if g.n {
            g.cmp(g.a, 0xE0);
            g.c
        } else {
            g.cmp(g.a, 32);
            !g.c
        };
        if visible {
            let t = g.m[T];
            g.m[T] = g.asl(t);
            g.a = g.rol(g.a);
            let t = g.m[T];
            g.m[T] = g.asl(t);
            g.a = g.rol(g.a);
            g.c = false;
            g.a = g.adc(g.a, 80);
            g.m[S::xPixelCoord] = g.a;
            g.a = g.nz(g.m[S::objectPitchAngle + g.x as usize]);
            g.m[S::yPixelCoord] = g.a;
            g.a = g.nz(g.m[S::objectSize + g.x as usize]);
            g.m[S::scaleUp] = g.a;
            g.jsr(DrawObject);
        }
    }
    g.x = g.nz(g.m[S::xStoreDraw]);
}

/// Draw the visible corner markers, then empty the list.
pub fn DrawCornerMarkers(g: &mut GameState) {
    g.y = g.nz(0);
    loop {
        let mtd = g.m[S::markersToDraw];
        g.cmp(g.y, mtd);
        if g.z {
            break;
        }
        g.x = g.nz(g.m[S::markerListIndex + g.y as usize]);
        g.m[S::markerNumber] = g.y;
        g.a = g.nz(g.m[S::markerData + g.y as usize] & 0b0010_0000);
        if !g.z {
            g.a = g.nz(0b0000_1111);
            g.m[S::colourPalette + 2] = g.a;
        }
        g.a = g.nz(g.m[S::xMarkerHi + g.y as usize]);
        g.m[S::U] = g.a;
        let xml = g.nz(g.m[S::xMarkerLo + g.y as usize]);
        g.a = g.asl(xml);
        let u = g.m[S::U];
        g.m[S::U] = g.rol(u);
        g.m[T] = g.a;
        g.c = false;
        let xrl = g.m[S::xVergeRightLo + g.x as usize];
        g.m[S::V] = g.adc(g.a, xrl);
        let xrh = g.nz(g.m[S::xVergeRightHi + g.x as usize]);
        let uv = g.m[S::U];
        g.a = g.adc(xrh, uv);
        g.cmp(g.a, 24);
        let mut visible = !g.c;
        if !visible {
            g.cmp(g.a, 232);
            visible = g.c;
        }
        if visible {
            let vv = g.m[S::V];
            g.m[S::V] = g.asl(vv);
            g.a = g.rol(g.a);
            let vv = g.m[S::V];
            g.m[S::V] = g.asl(vv);
            g.a = g.rol(g.a);
            g.c = false;
            g.a = g.adc(g.a, 80);
            g.m[S::xPixelCoord] = g.a;
            g.a = g.nz(g.m[S::yVergeRight + g.x as usize]);
            g.m[S::yPixelCoord] = g.a;
            g.y = g.nz(2);
            loop {
                let tv = g.m[T];
                g.m[T] = g.asl(tv);
                let uv = g.m[S::U];
                g.m[S::U] = g.rol(uv);
                g.y = g.dec(g.y);
                if g.z {
                    break;
                }
            }
            g.a = g.nz(g.m[S::U]);
            if g.n {
                g.a = g.nz(g.a ^ 0xFF);
                g.c = false;
                g.a = g.adc(g.a, 1);
            }
            g.m[S::scaleUp] = g.a;
            g.a = g.nz(6);
            g.m[S::objectType] = g.a;
            g.jsr(DrawObject);
        }
        g.a = g.nz(0b1111_0000);
        g.m[S::colourPalette + 2] = g.a;
        let mn = g.nz(g.m[S::markerNumber]);
        g.y = g.inc(mn);
    }
    g.a = g.nz(0);
    g.m[S::markersToDraw] = g.a;
}

/// Draw the cars from the back of the field to the front.
pub fn DrawCars(g: &mut GameState) {
    g.x = g.nz(g.m[S::currentPosition]);
    let mut first = !g.n;
    loop {
        if !first {
            g.jsr(DrawCarInPosition);
        }
        first = false;
        g.jsr(GetPositionBehind);
        let pa = g.m[S::positionAhead];
        g.cmp(g.x, pa);
        if g.z {
            break;
        }
    }
    g.x = g.nz(22);
    loop {
        g.m[S::xStoreDraw] = g.x;
        g.jsr(DrawCarOrSign);
        g.x = g.dec(g.x);
        g.cmp(g.x, 20);
        if !g.c {
            break;
        }
    }
    g.x = g.nz(g.m[S::positionAhead]);
    g.jsr(DrawCarInPosition);
}

