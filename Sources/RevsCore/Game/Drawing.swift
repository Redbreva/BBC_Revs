import Foundation

// Categories: Drawing the track, Drawing pixels, Dashboard.
// Transliterated from `PYTHON/revs/game/drawing.py`.



/// Shift into bit 7 of `V` whether the `X`-th verge's yaw angle `x` has
/// `|x| >= 20` (set: off screen) or not (clear: on screen).
func CheckVergeOnScreen(_ g: GameState) throws {
    g.c = false;
    let xrh = g.m[S.xVergeRightHi &+ as_usize(g.x)];
    g.a = g.adc(xrh, 20);
    g.cmp(g.a, 40);
    let v = g.m[S.V];
    g.m[S.V] = g.ror(v);
}

/// Update the background colour of track line `Y` for a verge edge drawn
/// off the left of the screen (or of line `Y - 1`, if off the left-hand side).
func UpdateBackground(_ g: GameState) throws {
    var y = g.y;
    g.nz(g.m[S.vergeOnScreenEdge]);
    var a: UInt8
    var write = true;
    if g.n {
        y = g.dec(y);
        if g.code(S.upba1 &+ 1) == 0x20 {
            g.y = y;
            let target = as_usize(g.code16(S.upba1 &+ 2));
            try call_at(g, target);
            a = g.nz(g.a);
        } else {
            a = g.nz(g.m[S.backgroundColour &+ as_usize(y)]);
        }
        if !g.z {
            write = false;
        } else {
            a = g.nz(g.m[S.backgroundLeft]);
        }
    } else {
        a = g.nz(g.m[S.backgroundRight]);
    }
    if write {
        g.cmp(y, 80);
        if !g.c {
            let x = g.nz(g.m[S.playerSideways]);
            g.x = x;
            g.cmp(x, 40);
            if g.c {
                g.m[S.T] = a;
                let lo = g.nz(a & 3);
                g.cmp(lo, 3);
                a = g.nz(g.m[S.T]);
                if !g.c {
                    a = g.nz(a & 0xFC);
                }
            }
            g.m[S.backgroundColour &+ as_usize(y)] = a;
        }
    }
    g.a = a;
    g.y = y;
}

/// `GetScreenAddress` with `A` a character column (`0` to `39`).
func GetScreenAddress_minus2(_ g: GameState) throws {
    let a1 = g.asl(g.a);
    g.a = g.asl(a1);
    try GetScreenAddress(g);
}

/// Set `(Q P)` to the address of the character block containing pixel `(A, Y)`,
/// and `Y` to the pixel row within it.
func GetScreenAddress(_ g: GameState) throws {
    g.m[S.P] = g.a;
    g.nz(0);
    let p = g.m[S.P];
    g.m[S.P] = g.asl(p);
    g.m[S.Q] = g.rol(0);
    let y_nz = g.nz(g.y);
    let s1 = g.lsr(y_nz);
    let s2 = g.lsr(s1);
    let s3 = g.lsr(s2);
    let x = g.nz(s3);
    g.c = false;
    let ylo = g.m[S.yLookupLo &+ as_usize(x)];
    let p_2 = g.m[S.P];
    g.m[S.P] = g.adc(ylo, p_2);
    let yhi = g.m[S.yLookupHi &+ as_usize(x)];
    let q = g.m[S.Q];
    g.m[S.Q] = g.adc(yhi, q);
    let y_nz_2 = g.nz(g.y);
    let y_low = g.nz(y_nz_2 & 7);
    g.y = y_low;
    g.a = y_low;
    g.x = x;
}

/// Erase the rev counter needle by putting back the screen bytes saved in the line buffer.
func EraseRevCounter(_ g: GameState) throws {
    var x = g.nz(g.m[S.lineBufferSize]);
    if x == 0 {
        g.x = x;
        return;
    }
    x = g.dec(x);
    var a: UInt8
    while true {
        let xi = as_usize(x);
        g.m[S.P] = g.m[S.lineBufferAddrLo &+ xi];
        g.m[S.Q] = g.m[S.lineBufferAddrHi &+ xi];
        a = g.m[S.lineBufferPixel &+ xi];
        let addr = (as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8);
        g.scr[addr] = a;
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.m[S.lineBufferSize] = 0;
    g.a = a;
    g.x = x;
    g.y = 0;
}

/// Fill `leftSegment` or `rightSegment` (low byte of table in `A`) with
/// the verge buffer entry for each track line, from entry `X` to `Y - 1`.
func MapSegmentsToLines(_ g: GameState) throws {
    g.cv.segment_table = (g.cv.segment_table & 0xFF00) | (as_u16(g.a));
    g.m[S.vergeBufferEnd] = g.y;
    g.y = g.dec(g.y);
    g.m[S.U] = g.y;
    try g.jsr_site(S.MapSegmentsToLines &+ 8, CheckVergeOnScreen);
    let table = as_usize(g.cv.segment_table);
    var x = g.x;
    var y = g.m[S.horizonLine];
    var a = g.a;

    enum Step {
        case Maps1
        case Maps2
        case Maps4
        case Maps7
        case Maps8
        case Maps9
        case Maps14
    }
    var step = Step.Maps7;
    while true {
        if step == Step.Maps1 {
            g.nz(g.m[S.V]);
            if g.n {
                g.x = x;
                try CheckVergeOnScreen(g);
            }
            step = Step.Maps2;
        }
        if step == Step.Maps2 {
            a = g.nz(g.m[S.yVergeRight &+ as_usize(x)]);
            g.cmp(a, 80);
            if g.c {
                step = Step.Maps9;
            } else {
                let v = g.m[S.V];
                g.bit(a, v);
                var hidden = false;
                if g.n {
                    let next_y = g.m[S.yVergeRight &+ 1 &+ as_usize(x)];
                    g.cmp(a, next_y);
                    hidden = g.z;
                }
                if !hidden {
                    let nv = g.m[S.N];
                    g.cmp(a, nv);
                    hidden = g.c;
                }
                step = (hidden ? Step.Maps14 : Step.Maps4);
            }
        }
        if step == Step.Maps9 {
            a = g.nz(g.m[S.yVergeRight &+ as_usize(x)]);
            if !g.n {
                let nv = g.m[S.N];
                g.cmp(a, nv);
                if g.c {
                    a = g.nz(g.m[S.N]);
                    g.m[S.yVergeRight &+ as_usize(x)] = a;
                }
            }
            let x_nz = g.nz(x);
            x = g.nz(x_nz | 0x80);
            a = g.nz(0);
            step = Step.Maps4;
        }
        if step == Step.Maps14 {
            a = g.nz(0x80 | g.m[S.vergeDataRight &+ as_usize(x)]);
            g.m[S.vergeDataRight &+ as_usize(x)] = a;
            step = Step.Maps8;
        }
        if step == Step.Maps4 {
            g.m[S.RR] = a;
            a = g.nz(x);
            while true {
                let rr = g.m[S.RR];
                g.cmp(y, rr);
                if g.z {
                    break;
                }
                g.m[table &+ as_usize(y)] = a;
                y = g.dec(y);
            }
            step = Step.Maps7;
        }
        if step == Step.Maps7 {
            g.m[S.N] = y;
            step = Step.Maps8;
        }
        if step == Step.Maps8 {
            x = g.inc(x);
            if g.n {
                break;
            }
            let u = g.m[S.U];
            g.cmp(x, u);
            step = (!g.c ? Step.Maps1 : Step.Maps9);
        }
    }
    x = g.m[S.vergeDepthOfField];
    while true {
        a = g.nz(g.m[S.vergeDataRight &+ as_usize(x)]);
        if !g.n {
            break;
        }
        x = g.inc(x);
        let u = g.m[S.U];
        g.cmp(x, u);
        if g.c {
            break;
        }
    }
    g.m[S.vergeDepthOfField] = x;
    g.a = a;
    g.x = x;
    g.y = y;
}

/// Starting at verge buffer entry `A`, set the background colour of each
/// track line whose verge crosses the left edge of the screen, using mask `X`.
func SetVergeBackground(_ g: GameState) throws {
    g.m[S.GG] = g.x;
    g.m[S.U] = g.a;
    let vbe = g.m[S.vergeBufferEnd];
    g.m[S.vergeBufferEnd] = g.dec(vbe);
    var a = g.nz(g.m[S.playerSideways]);
    g.cmp(a, 40);
    var x: UInt8
    var y: UInt8
    if !g.c {
        while true {
            x = g.nz(g.m[S.U]);
            let vbe = g.m[S.vergeBufferEnd];
            g.cmp(x, vbe);
            if g.c {
                break;
            }
            y = g.nz(g.m[S.yVergeRight &+ as_usize(x)]);
            g.cmp(y, 80);
            if !g.c {
                a = g.nz(g.m[S.vergeDataRight &+ as_usize(x)]);
                if !g.n {
                    a = g.nz(g.m[S.GG]);
                    g.cmp(a, 0x14);
                    if g.z {
                        g.m[S.W] = g.m[S.xVergeRightHi &+ as_usize(x)];
                        a = g.m[S.xVergeRightHi &+ 16 &+ as_usize(x)];
                    } else {
                        g.m[S.W] = g.m[S.xVergeRightHi &+ 16 &+ as_usize(x)];
                        a = g.m[S.xVergeRightHi &+ as_usize(x)];
                    }
                    g.c = false;
                    a = g.adc(a, 20);
                    if !g.n {
                        g.c = false;
                        let w = g.m[S.W];
                        a = g.adc(w, 20);
                        if g.n {
                            while true {
                                g.nz(g.m[S.vergeDataRight &+ 1 &+ as_usize(x)]);
                                if !g.n {
                                    break;
                                }
                                x = g.inc(x);
                                let u = g.m[S.U];
                                g.m[S.U] = g.inc(u);
                                let vbe = g.m[S.vergeBufferEnd];
                                g.cmp(x, vbe);
                                if g.c {
                                    break;
                                }
                            }
                            let bg = g.m[S.backgroundColour &+ as_usize(y)];
                            g.m[S.T] = bg;
                            a = g.nz(bg);
                            var write = true;
                            if a != 0 {
                                a = g.nz(a & 0x1C);
                                let gg = g.m[S.GG];
                                g.cmp(a, gg);
                                if !g.z {
                                    let r = g.ror(a);
                                    a = g.nz(r ^ g.m[S.T]);
                                    write = !g.n;
                                }
                            }
                            if write {
                                let vdr = g.nz(g.m[S.vergeDataRight &+ as_usize(x)]);
                                a = g.nz(vdr & 3);
                                a = g.nz(a | g.m[S.GG]);
                                g.m[S.backgroundColour &+ as_usize(y)] = a;
                            }
                        }
                    }
                }
            }
            let u = g.m[S.U];
            g.m[S.U] = g.inc(u);
        }
    }
    x = g.m[S.vergeDepthOfField];
    y = g.inc(g.m[S.yVergeRight &+ as_usize(x)]);
    g.a = a;
    g.x = x;
    g.y = y;
}

/// Count an interrupt, and turn the tyres on the dashboard by flipping
/// their tread pattern when enough distance has been covered.
func AnimateTyres(_ g: GameState) throws {
    let ic = g.m[S.irqCounter];
    g.m[S.irqCounter] = g.inc(ic);
    g.c = false;
    let psh = g.m[S.playerSpeedHi];
    var a = g.adc(psh, 48);
    let tt = g.m[S.tyreTravel];
    a = g.adc(a, tt);
    g.m[S.tyreTravel] = a;
    g.a = a;
    if !g.c {
        return;
    }
    g.a = g.nz(g.m[S.playerMoving]);
    if g.z {
        return;
    }
    var x: u8 = 4;
    while true {
        let xi = as_usize(x);
        g.scr[S.tyreLeft3 &+ xi] = g.nz(g.scr[S.tyreLeft3 &+ xi] ^ g.m[S.tyreTreadLeft &+ xi]);
        a = g.nz(g.scr[S.tyreRight3 &+ xi] ^ g.m[S.tyreTreadRight &+ xi]);
        g.scr[S.tyreRight3 &+ xi] = a;
        g.cmp(x, 3);
        let both: Bool
        if !g.c {
            g.scr[S.tyreLeft1 &+ xi] = g.nz(g.scr[S.tyreLeft1 &+ xi] ^ 0xF0);
            a = g.nz(g.scr[S.tyreRight1 &+ xi] ^ 0xF0);
            g.scr[S.tyreRight1 &+ xi] = a;
            both = g.z
        } else {
            both = true
        }
        if both {
            g.scr[S.tyreLeft2 &+ xi] = g.nz(g.scr[S.tyreLeft2 &+ xi] ^ 0xC0);
            a = g.nz(g.scr[S.tyreRight2 &+ xi] ^ 0x30);
            g.scr[S.tyreRight2 &+ xi] = a;
        }
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.a = a;
    g.x = x;
}

/// Draw the lines `N` to `A - 1` of mirror segment `Y` as a car, and the rest as mirror;
/// or clear the segment if `A = 0`. `Y` is preserved.
func DrawCarInMirror(_ g: GameState) throws {
    mirror(g, g.y, g.m[S.N], g.a);
    g.m[S.RR] = g.a;
    g.m[S.G] = g.y;
    let yi = as_usize(g.y);
    g.m[S.Q] = g.m[S.mirrorAddressHi &+ yi];
    g.m[S.P] = g.m[S.mirrorAddressLo &+ yi];
    g.m[S.W] = g.m[S.startMirror &+ yi];
    var y = g.nz(g.m[S.endMirror &+ yi]);
    var a: UInt8
    while true {
        a = g.nz(0xF0);
        let rr = g.m[S.RR];
        g.cmp(y, rr);
        if !g.c {
            let nv = g.m[S.N];
            g.cmp(y, nv);
            if g.c {
                let r = g.sheila(0x68);
                g.x = g.nz(r);
                let cbyte = g.code(0x2000 &+ as_usize(g.x));
                a = g.nz(a & cbyte);
                a = g.nz(a & g.m[S.engineStatus]);
            }
        }
        let addr = (((as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8)) &+ as_usize(y)) & 0xFFFF;
        g.scr[addr] = a;
        y = g.dec(y);
        if g.n {
            let y_nz = g.nz(y);
            a = g.nz(y_nz & 7);
            g.cmp(a, 7);
            if g.c {
                g.c = true;
                let p = g.m[S.P];
                a = g.sbc(p, 0x38);
                g.m[S.P] = a;
                let q = g.m[S.Q];
                a = g.sbc(q, 1);
                g.m[S.Q] = a;
            }
        }
        let w = g.m[S.W];
        g.cmp(y, w);
        if !g.c {
            break;
        }
    }
    g.a = a;
    g.y = g.nz(g.m[S.G]);
}

/// Count the starting lights down once the engine is running, and show them on the dashboard.
func ShowStartingLights(_ g: GameState) throws {
    g.a = g.nz(g.m[S.raceStarted]);
    if !g.n {
        return;
    }
    var x = g.nz(g.m[S.raceStarting]);
    if g.z {
        g.x = x;
        return;
    }
    enum Step {
        case Star1
        case Star2
        case Star3
        case Star5
    }
    var step = Step.Star2;
    if g.n {
        g.cmp(x, 128);
        if g.z {
            let es = g.m[S.engineStatus];
            g.bit(g.a, es);
            if g.n {
                x = g.nz(240);
            }
            step = Step.Star1;
        }
    }
    if step == Step.Star2 {
        g.cmp(x, 160);
        if g.z {
            let mlc = g.nz(g.m[S.mainLoopCounterLo]);
            g.nz(mlc & 63);
            if g.z {
                x = g.nz(40);
                step = Step.Star5;
            } else {
                step = Step.Star3;
            }
        } else {
            x = g.dec(x);
            if !g.n {
                step = Step.Star5;
            } else {
                g.cmp(x, 192);
                step = (g.c ? Step.Star1 : Step.Star3);
            }
        }
    }
    var (a, y) = switch step {
        case Step.Star1: (g.nz(0x80), g.nz(0))
        case Step.Star3: (g.nz(0xA5), g.nz(0x77))
        default: (g.nz(0xF2), g.nz(0x05))
    }
    g.m[S.raceStarting] = x;
    let pushed = a;
    g.m[S.T] = y;
    a = g.nz(0xF0);
    x = 9;
    while true {
        g.m[S.dashData37 &+ 36 &+ as_usize(x)] = a;
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    a = g.nz(pushed);
    x = 5;
    while true {
        g.m[S.dashData37 &+ 38 &+ as_usize(x)] = a;
        a = g.nz(a ^ g.m[S.T]);
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
}

/// Scale the object scaffold entries `QQ` to `II - 1` by `scaleUp` and `scaleDown`
/// into `scaledScaffold` (and negated at `scaledScaffold + 8`). Returns `C` set on overflow.
func ScaleObject(_ g: GameState) throws {
    var a = g.m[S.scaleUp];
    g.m[S.scaleRange] = a;
    for i in 1..<6 {
        a = g.lsr(a);
        g.m[S.scaleRange &+ i] = a;
    }
    var y = g.m[S.QQ];
    var x: UInt8
    g.nz(0);
    g.m[S.W] = 0;
    while true {
        a = g.nz(g.m[S.objectScaffold &+ as_usize(y)]);
        if g.n {
            x = g.nz(a & 7);
            a = g.nz(g.m[S.scaleRange &- 2 &+ as_usize(x)]);
            g.m[S.T] = a;
            a = g.nz(g.m[S.objectScaffold &+ as_usize(y)]);
            g.m[S.U] = a;
            let s1 = g.lsr(a);
            let s2 = g.lsr(s1);
            a = g.lsr(s2);
            x = g.nz(a & 7);
            a = g.nz(g.m[S.scaleRange &- 2 &+ as_usize(x)]);
            g.c = false;
            let tv = g.m[S.T];
            a = g.adc(a, tv);
            let uv = g.m[S.U];
            g.bit(a, uv);
            if g.v {
                g.c = false;
                let sr1 = g.m[S.scaleRange &+ 1];
                a = g.adc(a, sr1);
            }
        } else {
            x = g.nz(a);
            a = g.nz(g.m[S.scaleRange &- 2 &+ as_usize(x)]);
        }
        x = g.nz(g.m[S.scaleDown]);
        if !g.z {
            while true {
                a = g.lsr(a);
                x = g.dec(x);
                if g.z {
                    break;
                }
            }
            a = g.adc(a, 0);
        }
        x = g.nz(g.m[S.W]);
        g.m[S.scaledScaffold &+ as_usize(x)] = a;
        a = g.nz(a ^ 0xFF);
        if !g.n {
            g.c = true;
            break;
        }
        g.c = false;
        a = g.adc(a, 1);
        g.m[S.scaledScaffold &+ 8 &+ as_usize(x)] = a;
        let w = g.m[S.W];
        g.m[S.W] = g.inc(w);
        y = g.inc(y);
        let ii = g.m[S.II];
        g.cmp(y, ii);
        if g.z {
            g.c = false;
            break;
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
}

/// Patch `FillAfterObject` (`X` = pointer, `Y` = branch, `A` = black) and run it.
func GetTyreDashEdge(_ g: GameState) throws {
    g.cv.tyre_edge_pointer = g.x;
    g.cv.tyre_edge_branch = g.y;
    g.cv.tyre_edge_black = g.a;
    try FillAfterObject(g);
}

/// Fill dash data block `blockNumber`, from `topTrackLine` down to `blockOffset`,
/// with the colours of the screen buffer to the right of an object.
func FillAfterObject(_ g: GameState) throws {
    var a = g.nz(g.m[S.blockNumber]);
    g.cmp(a, 40);
    if g.c {
        g.a = a;
        return;
    }
    g.c = false;
    a = g.adc(a, as_u8((((S.dashData >> 8) << 1) & 0xFF)));
    a = g.lsr(a);
    g.m[S.Q] = a;
    let z0 = g.nz(0);
    a = g.ror(z0);
    g.m[S.P] = a;
    g.cv.tyre_edge_block = (as_u16(a)) | ((as_u16(g.m[S.Q])) << 8);
    let block = (as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8);
    let bo = as_usize(g.m[S.blockOffset]);
    g.m[S.W] = g.nz(g.m[(block &+ bo) & 0xFFFF]);
    g.nz(0xAA);
    g.m[(block &+ bo) & 0xFFFF] = 0xAA;
    g.y = g.m[S.topTrackLine];

    enum Step {
        case Edge1
        case Edge3
        case Edge4
        case Edge5
        case Edge6
        case Edge7
        case Edge10
    }
    var step = Step.Edge4;
    while true {
        if step == Step.Edge1 {
            g.cmp(g.a, 0x55);
            if g.z {
                g.a = g.nz(0);
            }
            let rs = (as_usize(g.m[S.R])) | ((as_usize(g.m[S.S])) << 8);
            g.m[(rs &+ as_usize(g.y)) & 0xFFFF] = g.a;
            step = Step.Edge3;
        }
        if step == Step.Edge3 {
            g.y = g.dec(g.y);
            step = Step.Edge4;
        }
        if step == Step.Edge4 {
            g.a = g.nz(g.m[(block &+ as_usize(g.y)) & 0xFFFF]);
            step = (g.a != 0 ? Step.Edge10 : Step.Edge5);
        }
        if step == Step.Edge5 {
            try GetColour(g);
            step = (!g.z ? Step.Edge7 : Step.Edge6);
        }
        if step == Step.Edge6 {
            g.a = g.nz(g.cv.tyre_edge_black);
            step = Step.Edge7;
        }
        if step == Step.Edge7 {
            let zp = as_usize(g.cv.tyre_edge_pointer);
            let base = (as_usize(g.m[zp])) | ((as_usize(g.m[(zp &+ 1) & 0xFF])) << 8);
            g.m[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
            g.y = g.dec(g.y);
            let teb = as_usize(g.cv.tyre_edge_block);
            g.x = g.nz(g.m[(teb &+ as_usize(g.y)) & 0xFFFF]);
            if g.z {
                step = Step.Edge7;
                continue;
            }
            g.a = g.nz(g.x);
            step = Step.Edge10;
        }
        if step == Step.Edge10 {
            g.cmp(g.a, 0xAA);
            if !g.z {
                let off = as_isize(as_i8(g.cv.tyre_edge_branch));
                let target = as_usize((as_isize((S.edge11 &+ 2)) &+ off)) & 0xFFFF;
                if target == S.edge1 {
                    step = Step.Edge1;
                } else if target == S.edge3 {
                    step = Step.Edge3;
                } else {
                    fatalError("FillAfterObject: edge11 branches to &\(target)");
                }
                continue;
            }
            g.a = g.nz(0);
            g.m[(block &+ as_usize(g.y)) & 0xFFFF] = 0;
            let bo = g.m[S.blockOffset];
            g.cmp(g.y, bo);
            if !g.z {
                step = Step.Edge5;
                continue;
            }
            g.a = g.nz(g.m[S.W]);
            g.m[(block &+ as_usize(g.y)) & 0xFFFF] = g.a;
            return;
        }
    }
}

/// Show the car behind us in whichever wing mirror segment it falls in,
/// and clear the segments it has left.
func UpdateMirrors(_ g: GameState) throws {
    let pb = as_usize(g.m[S.positionBehind]);
    let x = g.nz(g.m[S.driversInOrder &+ pb]);
    g.x = x;
    var a = g.nz(g.m[S.objectStatus &+ as_usize(x)]);
    if !g.n {
        let os = g.m[S.objectSize &+ as_usize(x)];
        let s1 = g.lsr(os);
        let s2 = g.lsr(s1);
        a = g.lsr(s2);
        g.m[S.T] = a;
        g.c = false;
        g.m[S.TT] = g.adc(a, 0xB6);
        g.c = true;
        let tv = g.m[S.T];
        g.m[S.N] = g.sbc(0xB6, tv);
        g.c = true;
        let oy = g.m[S.objYawAngleHi &+ as_usize(x)];
        let py = g.m[S.playerYawAngleHi];
        a = g.sbc(oy, py);
        g.c = true;
        let sb = g.sbc(a, 4);
        let r1 = g.lsr(sb);
        let r2 = g.lsr(r1);
        a = g.lsr(r2);
    }
    g.m[S.V] = a;
    var y: u8 = 5;
    while true {
        a = g.nz(g.m[S.V]);
        let ms = g.m[S.mirrorSegment &+ as_usize(y)];
        g.cmp(a, ms);
        let draw: Bool
        if g.z {
            a = g.nz(g.m[S.TT]);
            draw = true
        } else {
            a = g.nz(g.m[S.mirrorContents &+ as_usize(y)]);
            if g.z {
                draw = false
            } else {
                a = g.nz(0);
                draw = true
            }
        }
        if draw {
            g.m[S.mirrorContents &+ as_usize(y)] = a;
            g.a = a;
            g.y = y;
            try DrawCarInMirror(g);
            a = g.a;
            y = g.y;
        }
        y = g.dec(y);
        if g.n {
            break;
        }
    }
    g.a = a;
    g.y = y;
}

func step_op(_ g: GameState, _ op: u8, _ x: u8, _ y: u8) throws -> (u8, u8) {
    switch op {
        case 0xE8: (g.inc(x), y)
        case 0xCA: (g.dec(x), y)
        case 0xC8: (x, g.inc(y))
        case 0x88: (x, g.dec(y))
        default: fatalError("DrawDashboardLine: step &\(op)")
    }
}

/// Draw the rev counter hand for `revCount`, falling through into `DrawDashboardLine`.
func DrawRevCounter(_ g: GameState) throws {
    g.a = g.nz(0);
    g.m[S.H] = 0;
    var a = g.nz(g.m[S.revCount]);
    g.cmp(a, 30);
    if !g.c {
        a = g.nz(30);
    }
    g.m[S.T] = a;
    a = g.lsr(a);
    g.c = false;
    let tv = g.m[S.T];
    let ad = g.adc(a, tv);
    a = g.ror(ad);
    g.c = true;
    a = g.sbc(a, 76);
    if !g.c {
        a = g.adc(a, 152);
    }
    var x = g.nz(0xFF);
    g.c = true;
    while true {
        x = g.inc(x);
        a = g.sbc(a, 38);
        if !g.c {
            break;
        }
    }
    a = g.adc(a, 38);
    g.cmp(a, 19);
    if g.c {
        a = g.sbc(a, 19);
        a = g.nz(a ^ 0xFF);
        g.c = false;
        a = g.adc(a, 20);
        g.c = true;
    }
    let y = g.nz(a);
    g.m[S.T] = y;
    let x1 = g.nz(x);
    let x2 = g.nz(x1 & 3);
    x = g.nz(x2);
    let x_nz = g.nz(x);
    a = g.rol(x_nz);
    g.m[S.V] = a;
    a = g.nz(a & 0xFC);
    if !g.z {
        a = g.nz(7);
    }
    g.m[S.W] = a;
    let hp = g.nz(g.m[S.handPixels &+ as_usize(y)]);
    g.m[S.SS] = hp;
    g.m[S.U] = hp;
    let sdl = g.nz(g.m[S.startDialLo &+ as_usize(x)]);
    g.m[S.P] = g.nz(sdl & 0xF8);
    let sdl2 = g.nz(g.m[S.startDialLo &+ as_usize(x)]);
    let y_out = g.nz(sdl2 & 7);
    a = g.nz(g.m[S.startDialHi &+ as_usize(x)]);
    g.m[S.Q] = a;
    g.a = a;
    g.x = x;
    g.y = y_out;
    try DrawDashboardLine(g);
}

/// Draw a white rev counter hand or a black steering wheel line in mode 5 screen memory.
func DrawDashboardLine(_ g: GameState) throws {
    let x0 = as_usize(g.nz(g.m[S.V]));
    g.cv.dash_line_short_step = g.nz(g.m[S.shortAxis &+ x0]);
    g.cv.dash_line_step = g.nz(g.m[S.stepAxis &+ x0]);
    var x = g.nz(g.m[S.W]);
    var y = g.y;
    g.c = true;
    let ss = g.m[S.SS];
    var a = g.sbc(0, ss);
    g.c = false;
    while true {
        let tv = g.m[S.T];
        a = g.adc(a, tv);
        if g.c {
            let ss = g.m[S.SS];
            a = g.sbc(a, ss);
            let op = g.cv.dash_line_short_step;
            (x, y) = try step_op(g, op, x, y);
        }
        g.m[S.II] = a;
        let x_nz = g.nz(x);
        let x_lsr = g.lsr(x_nz);
        let x_mask = g.nz(x_lsr & 3);
        a = g.nz(x_mask | g.m[S.H]);
        g.m[S.V] = a;
        a = g.nz(x);
        var fall_to_dlin4 = !g.n;
        if g.n {
            x = g.nz(7);
            g.c = true;
            let p = g.m[S.P];
            a = g.sbc(p, 8);
            g.m[S.P] = a;
            if !g.c {
                let q = g.m[S.Q];
                g.m[S.Q] = g.dec(q);
                fall_to_dlin4 = true;
            }
        }
        if fall_to_dlin4 {
            g.cmp(a, 8);
            if g.c {
                x = g.nz(0);
                g.c = false;
                let p = g.m[S.P];
                a = g.adc(p, 8);
                g.m[S.P] = a;
                if g.c {
                    let q = g.m[S.Q];
                    g.m[S.Q] = g.inc(q);
                }
            }
        }
        g.m[S.W] = x;
        x = g.nz(g.m[S.lineBufferSize]);
        a = g.nz(y);
        if g.n {
            g.c = true;
            let p = g.m[S.P];
            g.m[S.P] = g.sbc(p, 0x40);
            let q = g.m[S.Q];
            g.m[S.Q] = g.sbc(q, 1);
            y = g.nz(7);
            a = g.nz(y);
        } else {
            g.cmp(a, 8);
            if g.c {
                g.c = false;
                let p = g.m[S.P];
                g.m[S.P] = g.adc(p, 0x40);
                let q = g.m[S.Q];
                g.m[S.Q] = g.adc(q, 1);
                y = g.nz(0);
                a = g.nz(y);
            }
        }
        let xi = as_usize(x);
        g.m[S.lineBufferAddrLo &+ xi] = g.nz(a | g.m[S.P]);
        g.m[S.lineBufferAddrHi &+ xi] = g.nz(g.m[S.Q]);
        let addr = (((as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8)) &+ as_usize(y)) & 0xFFFF;
        a = g.nz(g.scr[addr]);
        g.m[S.lineBufferPixel &+ xi] = a;
        let lbs = g.m[S.lineBufferSize];
        g.m[S.lineBufferSize] = g.inc(lbs);
        x = g.nz(g.m[S.V]);
        a = g.nz(a & g.m[S.yLookupLo &+ 8 &+ as_usize(x)]);
        a = g.nz(a | g.m[S.pixelByte &+ as_usize(x)]);
        g.scr[addr] = a;
        x = g.nz(g.m[S.W]);
        a = g.nz(g.m[S.II]);
        g.c = false;
        let op = g.cv.dash_line_step;
        (x, y) = try step_op(g, op, x, y);
        let uv = g.m[S.U];
        g.m[S.U] = g.dec(uv);
        if g.n {
            break;
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
}

/// For dash data blocks `X` to `A - 1`, from track line `Y` down, copy the pixels
/// along the tyre or dashboard edge into `(S R)` and fill the block to the right.
func GetTyreDashEdges(_ g: GameState) throws {
    g.m[S.blockCounter] = g.a;
    while true {
        g.m[S.blockNumber] = g.x;
        g.m[S.topTrackLine] = g.y;
        g.m[S.blockOffset] = g.nz(g.m[S.dashDataOffset &+ as_usize(g.x)]);
        g.x = g.nz(as_u8(S.R));
        g.y = g.nz(0xDF);
        g.a = g.nz(0);
        try GetTyreDashEdge(g);
        g.x = g.nz(as_u8(S.P));
        g.y = g.nz(0xE7);
        g.a = g.nz(0x55);
        let bn = g.m[S.blockNumber];
        g.m[S.blockNumber] = g.inc(bn);
        try GetTyreDashEdge(g);
        g.x = g.nz(g.m[S.blockNumber]);
        let bc = g.m[S.blockCounter];
        g.cmp(g.x, bc);
        if g.z {
            break;
        }
    }
}

/// Fill `X` dash data blocks to the left of block `blockNumber`, between
/// `topTrackLine` and `bottomTrackLine`, with pixel byte `leftOfEdge`.
func FillInsideObject(_ g: GameState) throws {
    var x = g.x;
    var a = g.nz(g.m[S.leftOfEdge]);
    if g.z {
        a = g.nz(0x55);
    }
    g.m[S.V] = a;
    g.c = true;
    let ttl = g.m[S.topTrackLine];
    a = g.sbc(0x7F, ttl);
    g.m[S.T] = a;
    let btl = g.m[S.bottomTrackLine];
    g.m[S.VV] = g.adc(a, btl);
    a = g.nz(g.m[S.blockNumber]);
    g.m[S.U] = a;
    g.c = false;
    let ad = g.adc(a, as_u8(((((S.dashData >> 8) << 1) &- 1) & 0xFF)));
    a = g.lsr(ad);
    g.m[S.Q] = a;
    g.m[S.S] = a;
    let z0 = g.nz(0);
    a = g.ror(z0);
    g.c = true;
    let tv = g.m[S.T];
    a = g.sbc(a, tv);
    g.m[S.P] = a;
    a = g.nz(a ^ 0x80);
    g.m[S.R] = a;
    if g.n {
        let sv = g.m[S.S];
        g.m[S.S] = g.dec(sv);
    }
    var first = true;
    var y: UInt8
    while true {
        if !(first && g.c) {
            let q = g.m[S.Q];
            g.m[S.Q] = g.dec(q);
            let sv = g.m[S.S];
            g.m[S.S] = g.dec(sv);
        }
        first = false;
        y = g.m[S.U];
        a = g.nz(g.m[S.fillDataOffset &- 1 &+ as_usize(y)]);
        let y1 = g.dec(y);
        y = g.dec(y1);
        g.m[S.U] = y;
        let btl = g.m[S.bottomTrackLine];
        g.cmp(a, btl);
        if g.c {
            let tv = g.m[S.T];
            a = g.adc(a, tv);
            y = g.nz(a);
            if g.n {
                g.cmp(x, 2);
                if !g.c {
                    g.a = a;
                    g.x = x;
                    g.y = y;
                    return;
                }
                let x1 = g.dec(x);
                x = g.dec(x1);
                if g.z {
                    g.a = a;
                    g.x = x;
                    g.y = y;
                    return;
                }
                continue;
            }
        } else {
            y = g.nz(g.m[S.VV]);
        }
        a = g.nz(g.m[S.V]);
        g.cmp(x, 2);
        let pq = (as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8);
        if !g.c {
            while true {
                g.m[(pq &+ as_usize(y)) & 0xFFFF] = a;
                y = g.inc(y);
                if g.n {
                    break;
                }
            }
            g.a = a;
            g.x = x;
            g.y = y;
            return;
        }
        let rs = (as_usize(g.m[S.R])) | ((as_usize(g.m[S.S])) << 8);
        while true {
            g.m[(pq &+ as_usize(y)) & 0xFFFF] = a;
            g.m[(rs &+ as_usize(y)) & 0xFFFF] = a;
            y = g.inc(y);
            if g.n {
                break;
            }
        }
        let x1 = g.dec(x);
        x = g.dec(x1);
        if g.z {
            g.a = a;
            g.x = x;
            g.y = y;
            return;
        }
    }
}

/// Copy the pixels along the tyre and dashboard edges into their edge tables.
func CopyTyreDashEdges(_ g: GameState) throws {
    for (table, top, first, after) in [
        (S.tyreRightEdge, UInt8(27), UInt8(3), UInt8(6)),
        (S.dashRightEdge, 43, 26, 34),
    ] {
        g.m[S.S] = g.nz(as_u8((table >> 8)));
        g.m[S.R] = g.nz(as_u8((table & 0xFF)));
        g.y = g.nz(top);
        g.x = g.nz(first);
        g.a = g.nz(after);
        try GetTyreDashEdges(g);
    }
}

/// Redraw the rev counter hand and the line on the steering wheel.
func UpdateDashboard(_ g: GameState) throws {
    try EraseRevCounter(g);
    try DrawRevCounter(g);
    var a = g.nz(g.m[S.steeringLo]);
    g.m[S.T] = a;
    g.lsr(a);
    let saved = g.php();
    a = (g.c ? g.nz(2) : g.nz(5));
    g.m[S.V] = a;
    a = g.nz(g.m[S.steeringHi]);
    let t = g.m[S.T];
    g.m[S.T] = g.asl(t);
    a = g.rol(a);

    enum Step {
        case Upda2
        case Upda3
        case Upda4
    }
    var step: Step
    if g.c {
        step = Step.Upda2
    } else {
        g.cmp(a, 38);
        if !g.c {
            step = Step.Upda4
        } else {
            g.cmp(a, 61);
            if !g.c {
                step = Step.Upda3
            } else {
                step = Step.Upda2
            }
        }
    }
    if step == Step.Upda2 {
        a = g.nz(60);
        step = Step.Upda3;
    }
    let x: UInt8
    let y: UInt8
    if step == Step.Upda3 {
        let inv = g.nz(a ^ 0xFF);
        a = g.adc(inv, 76);
        y = g.nz(a);
        g.m[S.T] = y;
        x = g.nz(g.m[S.wheelPixels &+ as_usize(y)]);
        g.m[S.SS] = x;
    } else {
        x = g.nz(a);
        g.m[S.T] = x;
        let v_nz = g.nz(g.m[S.V]);
        g.m[S.V] = g.nz(v_nz ^ 1);
        a = g.nz(g.m[S.wheelPixels &+ as_usize(x)]);
        g.m[S.SS] = a;
    }
    a = g.asl(a);
    g.c = false;
    let ad = g.adc(a, 4);
    a = g.nz(ad ^ 0xFF);
    let y_out = g.nz(a);
    a = g.nz(x);
    g.plp(saved);
    if g.c {
        a = g.nz(a ^ 0xFF);
    }
    g.c = false;
    a = g.adc(a, 80);
    g.m[S.W] = a;
    g.a = g.nz(a & 0xFC);
    g.x = x;
    g.y = y_out;
    try GetScreenAddress(g);
    let w_asl = g.asl(g.m[S.W]);
    let w_nz = g.nz(w_asl);
    g.m[S.W] = g.nz(w_nz & 7);
    g.m[S.H] = g.nz(4);
    g.a = g.nz(6);
    g.m[S.U] = g.a;
    try DrawDashboardLine(g);
}

/// Stop drawing the current verge edge: return from our caller's caller (`g.up = 1`),
/// updating the background colour first if `updateBackground` is set.
func StopDrawingEdge(_ g: GameState) throws {
    let s1 = g.inc(g.s);
    g.x = g.inc(s1);
    g.up = 1;
    g.a = g.nz(g.m[S.updateBackground]);
    if !g.z {
        try UpdateBackground(g);
    }
}

func y_step(_ g: GameState, _ op: u8, _ y: u8) throws -> u8 {
    switch op {
        case 0xEA: y
        case 0xC8: g.inc(y)
        case 0x88: g.dec(y)
        default: fatalError("verge byte routine: step &\(op)")
    }
}

func draw_verge_byte(_ g: GameState, _ first: usize, _ second: usize, _ step_in: u8, _ table: u16, _ step_out: u8) throws {
    g.m[S.II] = g.a;
    let y = try y_step(g, step_in, g.y);
    let rr = g.m[S.RR];
    g.cmp(y, rr);
    if g.z {
        g.y = y;
        try StopDrawingEdge(g);
        return;
    }
    let uu = g.nz(g.m[S.UU]);
    g.a = uu;
    g.m[(as_usize(table) &+ as_usize(y)) & 0xFFFF] = uu;
    let pa = (((as_usize(g.m[first])) | ((as_usize(g.m[first &+ 1])) << 8)) &+ as_usize(y)) & 0xFFFF;
    let pb = (((as_usize(g.m[second])) | ((as_usize(g.m[(second &+ 1) & 0xFF])) << 8)) &+ as_usize(y))
        & 0xFFFF;
    var a = g.nz(g.m[pa]);
    var draw = true;
    if !g.z {
        g.cmp(y, 44);
        if !g.c {
            g.a = a;
            g.y = y;
            try CheckDashData(g);
            draw = g.c;
        }
        if draw {
            g.cmp(a, 0x55);
            if g.z {
                a = g.nz(0);
            }
            let xi = as_usize(g.x);
            let ptl = g.nz(a & g.m[S.pixelsToLeft &+ xi]);
            a = g.nz(ptl | g.m[S.vergeEdgeRight &+ xi]);
            if g.z {
                a = g.nz(0x55);
            }
        }
    } else {
        a = g.nz(g.m[S.objectPalette &+ as_usize(g.x)]);
    }
    if draw {
        g.m[pa] = a;
        g.m[pb] = g.nz(g.m[S.JJ]);
    }
    g.a = g.nz(g.m[S.II]);
    g.y = try y_step(g, step_out, y);
    g.c = false;
}

/// Draw a verge edge byte on track line `Y` in `(S R)` and fill byte `JJ` in `(Q P)`.
func DrawVergeByteLeft(_ g: GameState) throws {
    let cv = g.cv;
    try draw_verge_byte(
        g,
        S.R,
        S.P,
        cv.verge_left_step_in,
        cv.verge_left_table,
        cv.verge_left_step_out,
    );
}

/// As `DrawVergeByteLeft`, for `(Q P)` and `(NN MM)`.
func DrawVergeByteRight(_ g: GameState) throws {
    let cv = g.cv;
    try draw_verge_byte(
        g,
        S.P,
        S.MM,
        cv.verge_right_step_in,
        cv.verge_right_table,
        cv.verge_right_step_out,
    );
}

enum EdgeStep {
    case Label(usize)
    case Ldx(u8)
    case Call(Routine)
    case Adc(usize, usize, usize)
    case Inc(usize)
    case Dec(usize)
    case Next(i8, u8, Bool, usize)
}

func edge_entry(_ bcc: usize, _ off: u8) -> usize {
    as_usize((as_isize((bcc &+ 2)) &+ (as_isize(as_i8(off))))) & 0xFFFF
}

func run_edge(_ g: GameState, _ steps: [EdgeStep], _ entry: usize) throws -> Bool {
    func find_label(_ target: usize) -> usize {
        guard let k = steps.firstIndex(where: { if case .Label(let addr) = $0 { return addr == target }; return false })
        else { fatalError("missing edge label &\(target)") }
        return k
    }
    var i = find_label(entry)

    while true {
        let step = steps[i];
        i &+= 1;
        switch step {
            case .Label: break
            case .Ldx(let v): g.x = g.nz(v)
            case .Call(let f):
                try g.jsr(f);
                if g.up > 0 {
                    g.up &-= 1;
                    return false;
                }
            case .Adc(let add, let sub, let lbl):
                let add_v = g.m[add];
                g.a = g.adc(g.a, add_v);
                if !g.c {
                    i = find_label(lbl);
                    continue;
                }
                let sub_v = g.m[sub];
                g.a = g.sbc(g.a, sub_v);
            case .Inc(let addr):
                let v = g.m[addr];
                g.m[addr] = g.inc(v);
            case .Dec(let addr):
                let v = g.m[addr];
                g.m[addr] = g.dec(v);
            case .Next(let dir, let limit, let clc, let lbl):
                for zp in [S.S, S.Q, S.NN, S.UU] {
                    let v = g.m[zp];
                    g.m[zp] = (dir > 0 ? g.inc(v) : g.dec(v));
                }
                g.x = g.nz(g.m[S.S]);
                g.cmp(g.x, limit);
                if clc {
                    g.c = false;
                }
                if !g.z {
                    i = find_label(lbl);
                    continue;
                }
                return true;
        }
    }
}

func draw_start(_ g: GameState, _ table: usize, _ delta: usize) throws -> u8 {
    let off = g.nz(g.m[table &+ as_usize(g.x)]);
    g.a = off;
    g.c = false;
    let inv = g.nz(g.m[delta] ^ 0xFF);
    g.a = g.adc(inv, 1);
    g.c = false;
    return off
}

/// Draw a steep verge edge from left to right.
func DrawSteepToRight(_ g: GameState) throws {
    let off = try draw_start(g, S.jumpSteepRight, S.TT);
    g.cv.steep_right_entry = off;
    let limit = as_u8((((S.dashData39 >> 8) &+ 1) & 0xFF));
    let steps = [
        EdgeStep.Label(S.stlr2),
        EdgeStep.Ldx(0),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Adc(S.SS, S.TT, S.stlr2),
        EdgeStep.Label(S.stlr3),
        EdgeStep.Ldx(1),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Adc(S.SS, S.TT, S.stlr3),
        EdgeStep.Label(S.stlr4),
        EdgeStep.Ldx(2),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Adc(S.SS, S.TT, S.stlr4),
        EdgeStep.Label(S.stlr5),
        EdgeStep.Ldx(3),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Adc(S.SS, S.TT, S.stlr5),
        EdgeStep.Inc(S.UU),
        EdgeStep.Label(S.stlr6),
        EdgeStep.Ldx(0),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Adc(S.SS, S.TT, S.stlr6),
        EdgeStep.Label(S.stlr7),
        EdgeStep.Ldx(1),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Adc(S.SS, S.TT, S.stlr7),
        EdgeStep.Label(S.stlr8),
        EdgeStep.Ldx(2),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Adc(S.SS, S.TT, S.stlr8),
        EdgeStep.Label(S.stlr9),
        EdgeStep.Ldx(3),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Adc(S.SS, S.TT, S.stlr9),
        EdgeStep.Next(1, limit, false, S.stlr2),
    ];
    try run_edge(g, steps, edge_entry(S.stlr1, off));
}

/// Draw a steep verge edge from right to left, then update background colour.
func DrawSteepToLeft(_ g: GameState) throws {
    let off = try draw_start(g, S.jumpSteepLeft, S.TT);
    g.cv.steep_left_entry = off;
    let limit = as_u8((((S.dashData0 >> 8).wrapping_sub(1)) & 0xFF));
    let steps = [
        EdgeStep.Label(S.strl2),
        EdgeStep.Ldx(3),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Adc(S.SS, S.TT, S.strl2),
        EdgeStep.Label(S.strl3),
        EdgeStep.Ldx(2),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Adc(S.SS, S.TT, S.strl3),
        EdgeStep.Label(S.strl4),
        EdgeStep.Ldx(1),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Adc(S.SS, S.TT, S.strl4),
        EdgeStep.Label(S.strl5),
        EdgeStep.Ldx(0),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Adc(S.SS, S.TT, S.strl5),
        EdgeStep.Dec(S.UU),
        EdgeStep.Label(S.strl6),
        EdgeStep.Ldx(3),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Adc(S.SS, S.TT, S.strl6),
        EdgeStep.Label(S.strl7),
        EdgeStep.Ldx(2),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Adc(S.SS, S.TT, S.strl7),
        EdgeStep.Label(S.strl8),
        EdgeStep.Ldx(1),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Adc(S.SS, S.TT, S.strl8),
        EdgeStep.Label(S.strl9),
        EdgeStep.Ldx(0),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Adc(S.SS, S.TT, S.strl9),
        EdgeStep.Next(-1, limit, true, S.strl2),
    ];
    if try run_edge(g, steps, edge_entry(S.strl1, off)) {
        try strl10(g);
    }
}

func strl10(_ g: GameState) throws {
    let step = g.nz(g.cv.verge_left_step_in);
    g.cv.steep_left_step = step;
    g.a = step;
    g.y = try y_step(g, step, g.y);
    try UpdateBackground(g);
}

/// Draw a shallow verge edge from left to right, filling with green where needed.
func DrawShallowToRight(_ g: GameState) throws {
    let off = g.nz(g.m[S.jumpShallowRight &+ as_usize(g.x)]);
    g.cv.shallow_right_entry = off;
    g.a = off;
    g.x = g.nz(128);
    g.c = false;
    let inv = g.nz(g.m[S.SS] ^ 0xFF);
    g.a = g.adc(inv, 1);
    g.c = false;
    let limit = as_u8((((S.dashData39 >> 8) &+ 1) & 0xFF));
    let steps = [
        EdgeStep.Label(S.shlr2),
        EdgeStep.Ldx(128),
        EdgeStep.Label(S.shlr3),
        EdgeStep.Adc(S.TT, S.SS, S.shlr5),
        EdgeStep.Label(S.shlr4),
        EdgeStep.Ldx(0),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Label(S.shlr5),
        EdgeStep.Adc(S.TT, S.SS, S.shlr7),
        EdgeStep.Label(S.shlr6),
        EdgeStep.Ldx(1),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Label(S.shlr7),
        EdgeStep.Adc(S.TT, S.SS, S.shlr9),
        EdgeStep.Label(S.shlr8),
        EdgeStep.Ldx(2),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Label(S.shlr9),
        EdgeStep.Adc(S.TT, S.SS, S.shlr11),
        EdgeStep.Label(S.shlr10),
        EdgeStep.Ldx(3),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Label(S.shlr11),
        EdgeStep.Call(DrawGrassLeft),
        EdgeStep.Inc(S.UU),
        EdgeStep.Label(S.shlr12),
        EdgeStep.Adc(S.TT, S.SS, S.shlr14),
        EdgeStep.Label(S.shlr13),
        EdgeStep.Ldx(0),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Label(S.shlr14),
        EdgeStep.Adc(S.TT, S.SS, S.shlr16),
        EdgeStep.Label(S.shlr15),
        EdgeStep.Ldx(1),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Label(S.shlr16),
        EdgeStep.Adc(S.TT, S.SS, S.shlr18),
        EdgeStep.Label(S.shlr17),
        EdgeStep.Ldx(2),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Label(S.shlr18),
        EdgeStep.Adc(S.TT, S.SS, S.shlr20),
        EdgeStep.Label(S.shlr19),
        EdgeStep.Ldx(3),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Label(S.shlr20),
        EdgeStep.Call(DrawGrassRight),
        EdgeStep.Next(1, limit, false, S.shlr2),
    ];
    try run_edge(g, steps, edge_entry(S.shlr1, off));
}

/// Draw a shallow verge edge from right to left, then update background colour.
func DrawShallowToLeft(_ g: GameState) throws {
    let off = g.nz(g.m[S.jumpShallowLeft &+ as_usize(g.x)]);
    g.cv.shallow_left_entry = off;
    g.a = off;
    g.x = g.nz(128);
    g.c = false;
    let inv = g.nz(g.m[S.SS] ^ 0xFF);
    g.a = g.adc(inv, 1);
    g.c = false;
    let limit = as_u8((((S.dashData0 >> 8).wrapping_sub(1)) & 0xFF));
    let steps = [
        EdgeStep.Label(S.shrl2),
        EdgeStep.Ldx(128),
        EdgeStep.Label(S.shrl3),
        EdgeStep.Adc(S.TT, S.SS, S.shrl5),
        EdgeStep.Label(S.shrl4),
        EdgeStep.Ldx(3),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Label(S.shrl5),
        EdgeStep.Adc(S.TT, S.SS, S.shrl7),
        EdgeStep.Label(S.shrl6),
        EdgeStep.Ldx(2),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Label(S.shrl7),
        EdgeStep.Adc(S.TT, S.SS, S.shrl9),
        EdgeStep.Label(S.shrl8),
        EdgeStep.Ldx(1),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Label(S.shrl9),
        EdgeStep.Adc(S.TT, S.SS, S.shrl11),
        EdgeStep.Label(S.shrl10),
        EdgeStep.Ldx(0),
        EdgeStep.Call(DrawVergeByteRight),
        EdgeStep.Label(S.shrl11),
        EdgeStep.Call(DrawGrassRight),
        EdgeStep.Dec(S.UU),
        EdgeStep.Label(S.shrl12),
        EdgeStep.Adc(S.TT, S.SS, S.shrl14),
        EdgeStep.Label(S.shrl13),
        EdgeStep.Ldx(3),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Label(S.shrl14),
        EdgeStep.Adc(S.TT, S.SS, S.shrl16),
        EdgeStep.Label(S.shrl15),
        EdgeStep.Ldx(2),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Label(S.shrl16),
        EdgeStep.Adc(S.TT, S.SS, S.shrl18),
        EdgeStep.Label(S.shrl17),
        EdgeStep.Ldx(1),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Label(S.shrl18),
        EdgeStep.Adc(S.TT, S.SS, S.shrl20),
        EdgeStep.Label(S.shrl19),
        EdgeStep.Ldx(0),
        EdgeStep.Call(DrawVergeByteLeft),
        EdgeStep.Label(S.shrl20),
        EdgeStep.Call(DrawGrassLeft),
        EdgeStep.Next(-1, limit, true, S.shrl2),
    ];
    if try run_edge(g, steps, edge_entry(S.shrl1, off)) {
        try strl10(g);
    }
}

/// Draw the verge edge from `(M, N)` to `(yaw X, pitch Y)`. Does nothing if `C` is set.
func DrawSegmentEdge(_ g: GameState) throws {
    verge_point(g, g.x, g.y, g.a, !g.c);
    let entry_flags = g.php();
    g.m[S.pixelMaskIndex] = g.a;
    g.a = g.nz(0);
    g.m[S.vergeOnScreenEdge] = 0;
    var x = g.x;
    var y = g.y;

    g.c = true;
    let yvr = g.m[S.yVergeRight &+ as_usize(y)];
    var a = g.sbc(yvr, 1);
    g.cmp(a, 78);
    if !g.c {
        a = g.nz(g.m[S.xVergeRightHi &+ as_usize(x)]);
        if g.n {
            a = g.nz(a ^ 0xFF);
        }
        g.cmp(a, 20);
    }
    let gg = g.m[S.GG];
    g.m[S.GG] = g.ror(gg);
    g.m[S.W] = g.nz(g.m[S.xVergeRightHi &+ as_usize(x)]);
    let xrl = g.nz(g.m[S.xVergeRightLo &+ as_usize(x)]);
    a = g.asl(xrl);
    let w = g.m[S.W];
    g.m[S.W] = g.rol(w);
    g.asl(a);
    let w_3 = g.m[S.W];
    g.m[S.W] = g.rol(w_3);
    g.c = false;
    let w_2 = g.nz(g.m[S.W]);
    g.m[S.W] = g.adc(w_2, 128);
    a = g.nz(g.m[S.yVergeRight &+ as_usize(y)]);
    g.m[S.RR] = a;
    g.m[S.thisYawIndex] = x;
    g.m[S.thisPitchIndex] = y;
    g.plp(entry_flags);

    var draw_edge = !g.c;
    if draw_edge {
        let gg = g.m[S.GG];
        g.bit(a, gg);
        if g.v {
            if g.n {
                draw_edge = false;
            } else {
                x = g.nz(g.m[S.M]);
                y = g.nz(g.m[S.N]);
                g.m[S.M] = g.nz(g.m[S.W]);
                g.m[S.N] = g.nz(g.m[S.RR]);
                g.m[S.W] = x;
                g.m[S.RR] = y;
                let vose = g.m[S.vergeOnScreenEdge];
                g.m[S.vergeOnScreenEdge] = g.dec(vose);
            }
        }
    }

    if draw_edge {
        g.c = true;
        let rr = g.m[S.RR];
        let nv = g.m[S.N];
        a = g.sbc(rr, nv);
        g.m[S.WW] = a;
        if g.n {
            g.c = true;
            let ww = g.m[S.WW];
            a = g.sbc(0, ww);
        }
        g.m[S.TT] = a;
        g.nz(g.m[S.GG] & 0xC0);
        if !g.z {
            y = g.nz(g.m[S.thisYawIndex]);
            x = g.nz(g.m[S.prevYawIndex]);
            g.c = true;
            let xrl_y = g.m[S.xVergeRightLo &+ as_usize(y)];
            let xrl_x = g.m[S.xVergeRightLo &+ as_usize(x)];
            g.m[S.T] = g.sbc(xrl_y, xrl_x);
            let xrh_y = g.m[S.xVergeRightHi &+ as_usize(y)];
            let xrh_x = g.m[S.xVergeRightHi &+ as_usize(x)];
            a = g.sbc(xrh_y, xrh_x);
            g.m[S.VV] = a;
            g.a = a;
            try Absolute16Bit(g);
            a = g.a;
            g.cmp(a, 64);
            enum Sub {
                case Dver5
                case Dver6
                case Dver7
            }
            var sub = Sub.Dver5;
            if !g.c {
                let tv = g.m[S.T];
                g.m[S.T] = g.asl(tv);
                a = g.rol(a);
                g.cmp(a, 64);
                sub = Sub.Dver6;
                if !g.c {
                    let tv = g.m[S.T];
                    g.m[S.T] = g.asl(tv);
                    a = g.rol(a);
                    sub = (g.n ? Sub.Dver5 : Sub.Dver7);
                }
            }
            if sub == Sub.Dver5 {
                let tt = g.m[S.TT];
                g.m[S.TT] = g.lsr(tt);
                sub = Sub.Dver6;
            }
            if sub == Sub.Dver6 {
                let tt = g.m[S.TT];
                g.m[S.TT] = g.lsr(tt);
            }
            g.m[S.SS] = a;
            g.m[S.VV] = g.nz(g.m[S.VV] ^ g.m[S.vergeOnScreenEdge]);
            a = g.nz(g.m[S.SS]);
        } else {
            g.c = true;
            let mv = g.m[S.M];
            let wv = g.m[S.W];
            a = g.sbc(mv, wv);
            let vv = g.m[S.VV];
            g.m[S.VV] = g.ror(vv);
            if !g.n {
                a = g.nz(a ^ 0xFF);
                g.c = false;
                a = g.adc(a, 1);
            }
        }
        g.m[S.SS] = a;
        if g.z && g.nz(a | g.m[S.TT]) == 0 {
            draw_edge = false;
        }
    }

    if draw_edge {
        a = g.nz(g.m[S.GG] & 0xC0);
        if !g.z {
            a = g.nz(g.m[S.VV] & 0x80);
        }
        g.m[S.updateBackground] = a;
        g.nz(g.m[S.WW]);
        if g.z {
            a = g.nz(g.m[S.vergeOnScreenEdge] ^ 0xFF);
            g.m[S.WW] = a;
        }
        a = (g.n ? g.nz(0x88) : g.nz(0xC8));
        g.cv.verge_left_step_out = a;
        g.cv.verge_right_step_out = a;
        a = g.nz(0xEA);
        g.cv.verge_left_step_in = a;
        g.cv.verge_right_step_in = a;
        y = g.nz(g.m[S.pixelMaskIndex]);
        x = g.nz(0);
        while true {
            a = g.nz(g.m[S.vergePixelMask &+ as_usize(y)]);
            g.m[S.objectPalette &+ as_usize(x)] = a;
            g.m[S.vergeEdgeRight &+ as_usize(x)] = g.nz(a & g.m[S.pixelsEdgeRight &+ as_usize(x)]);
            y = g.inc(y);
            x = g.inc(x);
            g.cmp(x, 4);
            if g.z {
                break;
            }
        }
        let vt = g.nz(g.m[S.vergeType]);
        let s1 = g.asl(vt);
        let s2 = g.asl(s1);
        a = g.asl(s2);
        g.m[S.T] = a;
        let op0 = g.nz(g.m[S.objectPalette]);
        let r1 = g.lsr(op0);
        let r2 = g.lsr(r1);
        a = g.lsr(r2);
        let a_m = g.nz(a & 3);
        let a_t = g.nz(a_m | g.m[S.T]);
        a = g.nz(a_t | 0x40);
        g.m[S.backgroundRight] = a;
        a = g.nz(g.m[S.objectPalette]);
        if g.z {
            a = g.nz(0x55);
            g.m[S.objectPalette] = a;
        }
        g.m[S.JJ] = a;
        let op3 = g.nz(g.m[S.objectPalette &+ 3]);
        let op3_r = g.lsr(op3);
        a = g.nz(op3_r & 1);
        let op3_v = g.m[S.objectPalette &+ 3];
        g.bit(a, op3_v);
        if g.n {
            a = g.nz(a | 2);
        }
        let a_80 = g.nz(a | 0x80);
        a = g.nz(a_80 | g.m[S.T]);
        g.m[S.backgroundLeft] = a;
        g.c = false;
        let tpi = g.nz(g.m[S.thisPitchIndex]);
        a = g.adc(tpi, 1);
        let vbe = g.m[S.vergeBufferEnd];
        g.cmp(a, vbe);
        var last = g.z;
        if !last {
            a = g.nz(g.m[S.RR]);
            g.cmp(a, 80);
            last = g.c;
        }
        if last {
            a = g.nz(0);
            let ww = g.m[S.WW];
            g.bit(a, ww);
            if !g.n {
                a = g.nz(79);
            }
        }
        g.m[S.RR] = a;

        g.c = true;
        let mv = g.m[S.M];
        a = g.sbc(mv, 48);
        g.m[S.U] = a;
        let a1 = g.lsr(a);
        a = g.lsr(a1);
        g.m[S.UU] = a;
        g.cmp(a, 40);
        if g.c {
            draw_edge = false;
        }
    }

    if draw_edge {
        let uu = g.m[S.UU];
        a = g.lsr(uu);
        g.c = false;
        a = g.adc(a, as_u8((S.dashData >> 8)));
        g.m[S.Q] = a;
        g.m[S.S] = a;
        g.c = false;
        g.m[S.NN] = g.adc(a, 1);
        let uv = g.nz(g.m[S.U]);
        x = g.nz(uv & 7);
        y = g.nz(g.m[S.N]);
        let ss = g.nz(g.m[S.SS]);
        let tt = g.m[S.TT];
        g.cmp(ss, tt);
        g.x = x;
        g.y = y;
        if g.c {
            let op0 = g.nz(g.m[S.objectPalette]);
            g.cmp(op0, 0xFF);
            let fill: Bool
            if g.z {
                fill = true
            } else {
                let bl = g.nz(g.m[S.backgroundLeft]);
                let bl3 = g.nz(bl & 3);
                g.cmp(bl3, 3);
                fill = g.z
            }
            if !fill {
                g.a = g.nz(0x60);
                g.cv.grass_left_op = 0x60;
                g.cv.grass_right_op = 0x60;
            } else {
                g.a = g.nz(0xE0);
                g.cv.grass_left_op = 0xE0;
                g.cv.grass_right_op = 0xE0;
                a = g.nz(g.m[S.vergeType]);
                g.cmp(a, 2);
                let r = g.ror(a);
                g.nz(r ^ g.m[S.VV]);
                if g.n {
                    a = g.nz(g.cv.verge_left_step_out);
                    g.cv.verge_left_step_in = a;
                    g.cv.verge_right_step_in = a;
                    a = g.nz(0xEA);
                    g.cv.verge_left_step_out = a;
                    g.cv.verge_right_step_out = a;
                    g.a = g.nz(g.m[S.WW]);
                    g.y = (!g.n ? g.dec(g.y) : g.inc(g.y));
                }
            }
            g.a = g.nz(g.m[S.VV]);
            try g.jsr(g.n ? DrawShallowToLeft : DrawShallowToRight);
        } else {
            g.a = g.nz(g.m[S.VV]);
            try g.jsr(g.n ? DrawSteepToLeft : DrawSteepToRight);
        }
    }

    g.a = g.nz(g.m[S.vergeOnScreenEdge]);
    if !g.n {
        g.m[S.M] = g.nz(g.m[S.W]);
        let rr = g.nz(g.m[S.RR]);
        g.m[S.N] = rr;
        g.a = rr;
    }
    g.x = g.nz(g.m[S.thisYawIndex]);
    g.y = g.nz(g.m[S.thisPitchIndex]);
}

/// Draw one verge edge (`Y`: `0..3`) into the screen buffer, from `A` to `vergeBufferEnd`.
func DrawVergeEdge(_ g: GameState) throws {
    verge_edge(g, g.y);
    g.m[S.vergeType] = g.y;
    let a = g.a;
    g.m[S.prevPitchIndex] = a;
    let vbe = g.m[S.vergeBufferEnd];
    g.cmp(a, vbe);
    if g.c {
        return;
    }
    g.c = false;
    let yi = as_usize(g.y);
    let ve = g.m[S.vergeEdgeInOut &+ yi];
    g.m[S.prevYawIndex] = g.adc(a, ve);
    let hi = g.nz(g.m[S.vergeTableHi &+ yi]);
    let lo = g.nz(g.m[S.vergeTableLo &+ yi]);
    let tbl = (as_u16(lo)) | ((as_u16(hi)) << 8);
    g.cv.verge_left_table = tbl;
    g.cv.verge_right_table = tbl;
    g.a = lo;
    g.x = g.nz(g.m[S.prevYawIndex]);
    g.y = g.nz(g.m[S.prevPitchIndex]);
    g.c = true;
    try g.jsr(DrawSegmentEdge);
    while true {
        g.x = g.inc(g.x);
        g.y = g.inc(g.y);
        let vbe = g.m[S.vergeBufferEnd];
        g.cmp(g.y, vbe);
        if g.c {
            return;
        }
        g.a = g.nz(g.m[S.vergeDataRight &+ as_usize(g.y)]);
        if g.n {
            continue;
        }
        g.a = g.nz(g.m[S.prevPitchIndex]);
        let dof = g.m[S.vergeDepthOfField];
        g.cmp(g.a, dof);
        enum Step {
            case Vedg2
            case Vedg3
            case Vedg4
            case Vedg5
        }
        var step: Step
        if !g.c {
            step = Step.Vedg2
        } else if !g.z {
            step = Step.Vedg3
        } else {
            g.a = g.nz(g.m[S.vergeDataRight &- 1 &+ as_usize(g.y)] & 3);
            if !g.z {
                step = Step.Vedg4
            } else {
                g.m[S.vergeDepthOfField] = g.y;
                g.c = true;
                g.a = g.nz(g.m[S.vergeType]);
                if g.z {
                    step = Step.Vedg5
                } else {
                    step = Step.Vedg2
                }
            }
        }
        if step == Step.Vedg2 {
            g.a = g.nz(g.m[S.pixelMaskNoVerge]);
            g.c = false;
            step = Step.Vedg5;
        } else if step == Step.Vedg3 {
            g.a = g.nz(g.m[S.vergeDataRight &- 1 &+ as_usize(g.y)] & 3);
            if !g.z {
                step = Step.Vedg4;
            } else {
                g.a = g.nz(g.m[S.vergeType]);
                g.cmp(g.a, 1);
                if g.z {
                    step = Step.Vedg5;
                } else {
                    g.cmp(g.a, 2);
                    if g.z {
                        step = Step.Vedg5;
                    } else {
                        g.a = g.nz(0);
                        step = Step.Vedg4;
                    }
                }
            }
        }
        if step == Step.Vedg4 {
            let s1 = g.asl(g.a);
            g.a = g.asl(s1);
            g.c = false;
            let pmv = g.m[S.pixelMaskVerge];
            g.a = g.adc(g.a, pmv);
        }
        try g.jsr(DrawSegmentEdge);
        g.m[S.prevPitchIndex] = g.y;
        g.m[S.prevYawIndex] = g.x;
    }
}

func draw_track_bytes(_ g: GameState, _ i_in: usize, _ at_in: usize) throws {
    var i = i_in
    var at = at_in
    while true {
        while i < 40 {
            let addr = draw_byte_addr(i);
            let dash = (S.dashData &+ 0x80 &* i &+ as_usize(g.x)) & 0xFFFF;
            if at == 0 {
                g.y = g.nz(g.m[dash]);
            }
            if at == 5 || g.y != 0 {
                g.nz(0);
                g.m[dash] = 0;
                g.a = g.nz(g.m[S.zeroIfYIs55 &+ as_usize(g.y)]);
            }
            at = 0;
            g.y = g.nz(as_u8(((8 &* i) & 0xFF)));
            let op = g.cv.draw_byte_op[i];
            if op == 0x60 {
                return;
            }
            precondition(op == 0x91, "DRAW_BYTE \(i): &\(op) at &?");
            let zp = (i >= 32 ? S.R : S.P);
            let base = (as_usize(g.m[zp])) | ((as_usize(g.m[zp &+ 1])) << 8);
            g.scr[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
            i &+= 1;
        }
        let op = g.cv.track_bytes_end_op;
        if op == 0x60 {
            return;
        }
        precondition(op == 0xE0, "byte3: &\(op)");
        g.cmp(g.x, 44);
        if g.z {
            return;
        }
        g.x = g.dec(g.x);
        try draw_track_line_start(g);
        i = 0;
    }
}

func jsr_draw_bytes(_ g: GameState, _ jsr: usize, _ low: u8) throws {
    let op = g.code(jsr);
    precondition(op == 0x20, "expected JSR at &\(jsr), found &\(op)");
    let target = (as_usize(low)) | ((as_usize(g.code(jsr &+ 2))) << 8);
    for i in 0..<40 {
        let base = draw_byte_addr(i);
        if target >= base {
            let at = target &- base;
            if at == 0 || at == 5 {
                try draw_track_bytes(g, i, at);
                return;
            }
        }
    }
    fatalError("JSR at &\(jsr) to &\(target), not a DRAW_BYTE entry");
}

func sta_at(_ g: GameState, _ sta: usize, _ low: u8, _ value: u8) throws {
    let target = (as_usize(low)) | ((as_usize(g.code(sta &+ 2))) << 8);
    guard let i = draw_byte_index(target) else { fatalError("STA at &\(sta) to &\(target), not a DRAW_BYTE opcode") }
    g.cv.draw_byte_op[i] = value;
}

func draw_track_line_start(_ g: GameState) throws {
    let y = g.inc(g.m[S.P]);
    g.a = g.nz(y);
    g.a = g.nz(g.a & 7);
    if !g.z {
        g.m[S.P] = y;
        g.m[S.R] = y;
    } else {
        g.a = g.nz(y);
        g.c = false;
        let a_new = g.adc(g.a, 0x38);
        g.m[S.P] = a_new;
        g.m[S.R] = a_new;
        let q_nz = g.nz(g.m[S.Q]);
        let q_new = g.adc(q_nz, 1);
        g.m[S.Q] = q_new;
        g.a = g.adc(q_new, 1);
        g.m[S.S] = g.a;
    }
    g.a = g.nz(g.m[S.backgroundColour &+ as_usize(g.x)]);
    g.y = g.nz(g.a & 3);
    g.a = g.nz(g.m[S.colourPalette &+ as_usize(g.y)]);
}

/// Draw the next pixel row of the track view.
func DrawTrackLine(_ g: GameState) throws {
    try draw_track_line_start(g);
    try DrawTrackBytes(g);
}

/// Draw pixel bytes `0` to `39` of a track line from dash data entry `X`.
func DrawTrackBytes(_ g: GameState) throws {
    try draw_track_bytes(g, 0, 0);
}

/// Draw the track into the screen buffer.
func DrawTrack(_ g: GameState) throws {
    new_pass(g);
    g.m[S.P] = g.nz(0x80);
    g.c = false;
    let hli = g.nz(g.m[S.horizonListIndex]);
    g.a = g.adc(hli, 40);
    g.x = g.nz(g.a);
    g.cmp(g.a, 49);
    if !g.c {
        g.a = g.nz(49);
    }
    g.m[S.vergeDepthOfField] = g.a;
    g.a = g.nz(as_u8((S.leftSegment & 0xFF)));
    g.m[S.R] = g.a;
    g.m[S.MM] = g.a;
    g.y = g.nz(g.m[S.segmentListPointer]);
    try g.jsr(MapSegmentsToLines);
    g.y = g.nz(0);
    g.m[S.pixelMaskVerge] = g.y;
    g.a = g.nz(g.m[S.vergeDepthOfField]);
    try g.jsr(DrawVergeEdge);
    g.a = g.nz(8);
    g.m[S.pixelMaskVerge] = g.a;
    g.y = g.nz(0);
    g.m[S.pixelMaskNoVerge] = g.y;
    g.y = g.inc(g.y);
    g.c = false;
    let hli_2 = g.nz(g.m[S.horizonListIndex]);
    g.a = g.adc(hli_2, 40);
    try g.jsr(DrawVergeEdge);
    g.a = g.nz(g.m[S.vergeDepthOfField]);
    g.x = g.nz(0b0000_0100);
    try g.jsr(SetVergeBackground);
    g.m[S.vergeTopLeft] = g.y;

    g.a = g.nz(g.m[S.horizonListIndex]);
    g.x = g.nz(g.a);
    g.cmp(g.a, 9);
    if !g.c {
        g.a = g.nz(9);
    }
    g.m[S.vergeDepthOfField] = g.a;
    g.x = g.nz(g.m[S.horizonListIndex]);
    g.a = g.nz(as_u8((S.rightSegment & 0xFF)));
    g.y = g.nz(g.m[S.segmentListRight]);
    try g.jsr(MapSegmentsToLines);
    g.a = g.nz(28);
    g.m[S.pixelMaskNoVerge] = g.a;
    g.a = g.nz(16);
    g.m[S.pixelMaskVerge] = g.a;
    g.y = g.nz(2);
    g.a = g.nz(g.m[S.horizonListIndex]);
    try g.jsr(DrawVergeEdge);
    g.a = g.nz(28);
    g.m[S.pixelMaskVerge] = g.a;
    g.y = g.nz(3);
    g.a = g.nz(g.m[S.vergeDepthOfField]);
    try g.jsr(DrawVergeEdge);
    g.a = g.nz(g.m[S.vergeDepthOfField]);
    g.x = g.nz(0b0001_0100);
    try g.jsr(SetVergeBackground);
    g.m[S.vergeTopRight] = g.y;
}

/// Copy the track view from the dash data blocks to the screen.
func DrawTrackView(_ g: GameState) throws {
    show(g);
    g.a = g.nz(0);
    g.m[S.P] = g.a;
    g.m[S.R] = g.a;
    g.x = g.nz(0x67);
    g.m[S.Q] = g.x;
    g.x = g.inc(g.x);
    g.m[S.S] = g.x;
    g.x = g.nz(79);
    try g.jsr(DrawTrackLine);
    g.a = g.nz(0x60);
    g.cv.track_bytes_end_op = g.a;
    while true {
        g.x = g.dec(g.x);
        g.y = g.nz(g.m[S.staDrawByte &+ as_usize(g.x)]);
        let v3 = g.cv.view3;
        g.cmp(g.y, v3);
        if !g.z {
            g.a = g.nz(0x91);
            try sta_at(g, S.view3, v3, g.a);
            g.cv.view4 = g.y;
            g.cv.view3 = g.y;
            g.a = g.nz(0x60);
            let v4 = g.cv.view4;
            try sta_at(g, S.view4, v4, g.a);
            g.y = g.nz(g.m[S.ldaDrawByte &+ as_usize(g.x)]);
            g.cv.view6 = g.y;
        }
        try g.jsr(DrawTrackLine);
        g.a = g.nz(g.a & g.m[S.leftDashMask &+ as_usize(g.x)]);
        g.a = g.nz(g.a | g.m[S.leftDashPixels &+ as_usize(g.x)]);
        let addr = (((as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8)) &+ as_usize(g.y)) & 0xFFFF;
        g.scr[addr] = g.a;
        g.a = g.nz(g.m[S.dashRightEdge &+ as_usize(g.x)]);
        g.a = g.nz(g.a & g.m[S.rightDashMask &+ as_usize(g.x)]);
        g.a = g.nz(g.a | g.m[S.rightDashPixels &+ as_usize(g.x)]);
        g.y = g.nz(g.a);
        let v6 = g.cv.view6;
        try jsr_draw_bytes(g, S.view6, v6);
        g.cmp(g.x, 28);
        if g.z {
            break;
        }
    }
    while true {
        g.x = g.dec(g.x);
        g.y = g.nz(g.m[S.staDrawByte &+ as_usize(g.x)]);
        let v8 = g.cv.view8;
        g.cmp(g.y, v8);
        if !g.z {
            g.a = g.nz(0x91);
            try sta_at(g, S.view8, v8, g.a);
            g.cv.view9 = g.y;
            g.cv.view8 = g.y;
            g.a = g.nz(0x60);
            let v9 = g.cv.view9;
            try sta_at(g, S.view9, v9, g.a);
        }
        g.y = g.inc(g.m[S.P]);
        g.a = g.nz(g.y);
        g.a = g.nz(g.a & 7);
        let row_above = g.z;
        if row_above {
            g.a = g.nz(g.y);
            g.c = false;
            let a_new = g.adc(g.a, 0x38);
            g.m[S.P] = a_new;
            g.m[S.R] = a_new;
            let q_nz = g.nz(g.m[S.Q]);
            let q_new = g.adc(q_nz, 1);
            g.m[S.Q] = q_new;
            g.a = g.adc(q_new, 1);
            g.m[S.S] = g.a;
        }
        if !row_above || g.c {
            g.m[S.P] = g.y;
            g.m[S.R] = g.y;
        }
        g.c = true;
        let b3 = g.nz(as_u8(((S.byte3 &+ 3) & 0xFF)));
        let sdbt = g.m[S.staDrawByteTyre &+ as_usize(g.x)];
        g.a = g.sbc(b3, sdbt);
        g.cv.view13 = g.a;
        g.y = g.nz(g.m[S.tyreEdgeIndex &+ as_usize(g.x)]);
        g.a = g.nz(g.m[S.tyreRightEdge &+ as_usize(g.x)]);
        g.a = g.nz(g.a & g.m[S.leftTyreMask &+ as_usize(g.y)]);
        g.a = g.nz(g.a | g.m[S.leftTyrePixels &+ as_usize(g.y)]);
        g.y = g.nz(g.a);
        let v13 = g.cv.view13;
        try jsr_draw_bytes(g, S.view13, v13);
        g.a = g.nz(g.a & g.m[S.leftDashMask &+ as_usize(g.x)]);
        g.a = g.nz(g.a | g.m[S.leftDashPixels &+ as_usize(g.x)]);
        let addr = (((as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8)) &+ as_usize(g.y)) & 0xFFFF;
        g.scr[addr] = g.a;
        g.y = g.nz(g.m[S.staDrawByteTyre &+ as_usize(g.x)]);
        let v14 = g.cv.view14;
        g.cmp(g.y, v14);
        if !g.z {
            g.a = g.nz(0x91);
            try sta_at(g, S.view14, v14, g.a);
            g.cv.view15 = g.y;
            g.cv.view14 = g.y;
            g.a = g.nz(0x60);
            let v15 = g.cv.view15;
            try sta_at(g, S.view15, v15, g.a);
        }
        g.y = g.nz(g.m[S.ldaDrawByte &+ as_usize(g.x)]);
        g.cv.view17 = g.y;
        g.a = g.nz(g.m[S.dashRightEdge &+ as_usize(g.x)]);
        g.a = g.nz(g.a & g.m[S.rightDashMask &+ as_usize(g.x)]);
        g.a = g.nz(g.a | g.m[S.rightDashPixels &+ as_usize(g.x)]);
        g.y = g.nz(g.a);
        let v17 = g.cv.view17;
        try jsr_draw_bytes(g, S.view17, v17);
        g.m[S.U] = g.y;
        g.y = g.nz(g.m[S.tyreEdgeIndex &+ as_usize(g.x)]);
        g.a = g.nz(g.a & g.m[S.rightTyreMask &+ as_usize(g.y)]);
        g.a = g.nz(g.a | g.m[S.rightTyrePixels &+ as_usize(g.y)]);
        g.y = g.nz(g.m[S.U]);
        let addr_r = (((as_usize(g.m[S.R])) | ((as_usize(g.m[S.S])) << 8)) &+ as_usize(g.y)) & 0xFFFF;
        g.scr[addr_r] = g.a;
        g.cmp(g.x, 3);
        if g.z {
            break;
        }
    }
    let v3 = g.nz(g.cv.view3);
    g.cv.view20 = v3;
    let v8 = g.nz(g.cv.view8);
    g.cv.view21 = v8;
    let v14 = g.nz(g.cv.view14);
    g.cv.view22 = v14;
    g.a = g.nz(0x91);
    try sta_at(g, S.view20, v3, g.a);
    try sta_at(g, S.view21, v8, g.a);
    try sta_at(g, S.view22, v14, g.a);
    g.a = g.nz(0xE0);
    g.cv.track_bytes_end_op = g.a;
}

