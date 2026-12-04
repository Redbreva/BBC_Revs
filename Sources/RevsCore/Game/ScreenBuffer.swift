import Foundation

// Category: Screen buffer.
// Transliterated from `PYTHON/revs/game/screen_buffer.py`.



func ptr(_ m: Mem, _ zp: usize) -> usize {
    (as_usize(m[zp])) | ((as_usize(m[zp &+ 1])) << 8)
}

/// Return `C` set if offset `Y` in dash data block `UU` points to dash data
/// (`Y != dashDataOffset[UU]`), clear if not. `A` and `X` preserved.
func CheckDashData(_ g: GameState) throws {
    g.m[S.T] = g.a;
    g.m[S.U] = g.x;
    let x = as_usize(g.m[S.UU]);
    let y = g.nz(g.y);
    let ddo = g.m[S.dashDataOffset &+ x];
    g.cmp(y, ddo);
    if g.z {
        g.c = false;
    }
    g.a = g.nz(g.m[S.T]);
    g.x = g.nz(g.m[S.U]);
}

/// Copy the 41 dash data blocks from the game code to screen memory
/// (`A` bit 7 clear) or back again (bit 7 set).
func CopyDashData(_ g: GameState) throws {
    g.m[S.T] = g.a;
    let values = if (g.a & 0x80) != 0 {
        g.cv.carried()
    } else {
        [Int: UInt8]()
    };
    for x in [Int(3), 2, 1, 0] {
        let v = g.m[S.dashDataAddress &+ x];
        g.m[S.P &+ x] = v;
    }
    var x: u8 = 0;
    var a: u8;
    var y: u8;
    while true {
        y = 79;
        a = g.nz(0);
        g.m[S.V] = 0;
        while true {
            let tv = g.m[S.T];
            g.bit(a, tv);
            let run = (ptr(g.m, S.R) &+ as_usize(y)) & 0xFFFF;
            let src_dst_is_scr = in_bitmap(run);
            if !g.n {
                let paddr = (ptr(g.m, S.P) &+ as_usize(y)) & 0xFFFF;
                let byte = g.m[paddr];
                if src_dst_is_scr {
                    g.scr[run] = byte;
                } else {
                    g.m[run] = byte;
                }
            }
            let cur = (src_dst_is_scr ? g.scr[run] : g.m[run]);
            a = (values[run] ?? cur);
            let paddr = (ptr(g.m, S.P) &+ as_usize(y)) & 0xFFFF;
            g.m[paddr] = a;
            let vv = g.m[S.V];
            g.m[S.V] = g.inc(vv);
            y = g.dec(y);
            a = y;
            let ddo = g.m[S.dashDataOffset &+ as_usize(x)];
            g.cmp(a, ddo);
            if g.z {
                break;
            }
        }
        g.c = true;
        let rv = g.m[S.R];
        let vv = g.m[S.V];
        a = g.sbc(rv, vv);
        g.m[S.R] = a;
        if !g.c {
            let sv = g.m[S.S];
            g.m[S.S] = g.dec(sv);
        }
        g.c = false;
        let pv = g.m[S.P];
        a = g.adc(pv, 0x80);
        g.m[S.P] = a;
        if g.c {
            let qv = g.m[S.Q];
            g.m[S.Q] = g.inc(qv);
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
    if (g.m[S.T] & 0x80) == 0 {
        g.cv.load_from_mem(g.m);
    }
}

/// `SetMarker+3` with `A` = the track line of verge buffer entry `X`.
func SetMarker(_ g: GameState) throws {
    g.a = g.nz(g.m[S.yVergeRight &+ as_usize(g.x)]);
    try SetMarker_plus3(g);
}

/// `SetMarker+6` with track line `A` and upper limit `Y`.
func SetMarker_plus3(_ g: GameState) throws {
    g.m[S.V] = g.y;
    g.y = g.nz(g.a);
    try SetMarker_plus6(g);
}

/// If `blockOffset <= Y < V` and byte `Y` of the dash data block at `(Q P)` is
/// zero, set it to the marker `&AA`. Returns `Y = V`.
func SetMarker_plus6(_ g: GameState) throws {
    let y = g.y;
    let vv = g.m[S.V];
    g.cmp(y, vv);
    if !g.c {
        let bo = g.m[S.blockOffset];
        g.cmp(y, bo);
        if g.c {
            let addr = (ptr(g.m, S.P) &+ as_usize(y)) & 0xFFFF;
            g.a = g.nz(g.m[addr]);
            if g.a == 0 {
                g.a = g.nz(0xAA);
                g.m[addr] = 0xAA;
            }
        }
    }
    g.y = g.nz(g.m[S.V]);
}

/// Push the verge edges off screen on track lines `0` to `horizonLine`, and
/// clear the background colour of all 80 track lines.
func ResetTrackLines(_ g: GameState) throws {
    var x = g.m[S.horizonLine];
    while true {
        let xi = as_usize(x);
        g.m[S.leftVergeStart &+ xi] = 0x80;
        g.m[S.leftTrackStart &+ xi] = 0x80;
        g.m[S.rightVergeStart &+ xi] = 0x80;
        g.m[S.rightGrassStart &+ xi] = 0x80;
        x = g.dec(x);
        if g.n {
            break;
        }
    }
    x = 79;
    while true {
        g.m[S.backgroundColour &+ as_usize(x)] = 0;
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
func SetBackground(_ g: GameState) throws {
    var x = g.m[S.horizonListIndex];
    var y = g.m[S.horizonLine];
    g.c = false;
    let xl = g.m[S.xVergeLeftHi &+ as_usize(x)];
    g.adc(xl, 20);
    var colour = UInt8(0x23);
    if g.n {
        g.c = false;
        let xr = g.m[S.xVergeRightHi &+ as_usize(x)];
        g.adc(xr, 20);
        if !g.n {
            colour = 0x20;
        }
    }
    var a = g.nz(colour);
    g.m[S.backgroundColour &+ as_usize(y)] = a;
    a = g.nz(0x21);
    y = 79;
    while true {
        x = g.nz(g.m[S.backgroundColour &+ as_usize(y)]);
        if x != 0 {
            a = x;
        }
        g.m[S.backgroundColour &+ as_usize(y)] = a;
        y = g.dec(y);
        if g.n {
            break;
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
}

func draw_grass(_ g: GameState, _ zp: usize, _ op: u8) throws {
    if op == 0x60 {
        return; // RTS: switched off
    }
    precondition(op == 0xE0, "grass routine starts with &\(op)");
    g.cmp(g.x, 128);
    if g.z {
        g.cmp(g.y, 44);
        let draw: Bool
        if !g.c {
            try CheckDashData(g);
            draw = g.c
        } else {
            draw = true
        }
        if draw {
            let x = g.nz(g.a);
            g.nz(0xFF);
            let addr = (ptr(g.m, zp) &+ as_usize(g.y)) & 0xFFFF;
            g.m[addr] = 0xFF;
            g.a = g.nz(x);
        }
    }
    g.x = g.nz(128);
    g.c = false;
}

/// Draw a green byte on track line `Y` in `(Q P)` if `X == 128` and `Y` has dash data.
func DrawGrassRight(_ g: GameState) throws {
    let op = g.cv.grass_right_op;
    try draw_grass(g, S.P, op);
}

/// As `DrawGrassRight`, for the dash data block at `(S R)`.
func DrawGrassLeft(_ g: GameState) throws {
    let op = g.cv.grass_left_op;
    try draw_grass(g, S.R, op);
}

/// Return in `A` the colour of the screen-buffer pixel byte on track line `Y`
/// in dash data block `blockNumber`.
func GetColour(_ g: GameState) throws {
    let y = g.y;
    let hl = g.m[S.horizonLine];
    g.cmp(y, hl);
    if g.c && !g.z {
        g.a = g.nz(g.m[S.horizonLine]);
        try SetMarker_plus3(g);
        g.a = g.nz(g.m[S.colourPalette &+ 1]);
        return;
    }
    g.m[S.T] = g.nz(0);
    var a = g.nz(g.m[S.blockNumber]);
    let yi = as_usize(y);
    for table in [S.leftVergeStart, S.leftTrackStart, S.rightVergeStart] {
        let tv = g.m[table &+ yi];
        g.cmp(a, tv);
        let t = g.m[S.T];
        g.m[S.T] = g.rol(t);
    }
    let rgs = g.m[S.rightGrassStart &+ yi];
    g.cmp(a, rgs);
    let t = g.nz(g.m[S.T]);
    a = g.rol(t);
    if a != 0 {
        a = g.lsr(a);
        if g.c {
            try gcol6(g);
            return;
        }
        a = g.lsr(a);
        if g.c {
            try gcol12(g);
            return;
        }
        g.lsr(a);
        if g.c {
            g.a = g.nz(g.m[S.colourPalette]);
            return;
        }
        try gcol8(g);
        return;
    }
    let bg = g.nz(g.m[S.backgroundColour &+ yi]);
    a = g.nz(bg & 0xEC);
    var left = false;
    for value in [UInt8(0x40), 0x88, 0x04] {
        g.cmp(a, value);
        if g.z {
            left = true;
            break;
        }
    }
    if left {
        let bg = g.nz(g.m[S.backgroundColour &+ yi]);
        if g.nz(bg & 0x10) != 0 {
            try gcol12(g);
        } else {
            try gcol8(g);
        }
    } else {
        g.nz(g.m[S.rightGrassStart &+ yi]);
        if !g.n {
            try gcol12(g);
        }
    }
    let yi_2 = as_usize(g.y);
    let bg_2 = g.nz(g.m[S.backgroundColour &+ yi_2]);
    let x = g.nz(bg_2 & 3);
    g.x = x;
    g.a = g.nz(g.m[S.colourPalette &+ as_usize(x)]);
}

func gcol6(_ g: GameState) throws {
    g.a = g.nz(g.m[S.colourPalette &+ 3]);
}

func gcol8(_ g: GameState) throws {
    let vtl = g.m[S.vergeTopLeft];
    g.cmp(g.y, vtl);
    if g.c {
        try gcol6(g);
        return;
    }
    let ls = g.nz(g.m[S.leftSegment &+ as_usize(g.y)]);
    g.x = ls;
    if g.n {
        try gcol14(g);
        return;
    }
    try SetMarker(g);
    while true {
        let y = g.y;
        let addr = (ptr(g.m, S.P) &+ as_usize(y)) & 0xFFFF;
        g.a = g.nz(g.m[addr]);
        if g.a != 0 {
            break;
        }
        g.a = g.nz(g.m[S.leftTrackStart &+ as_usize(y)]);
        if !g.n {
            let bn = g.m[S.blockNumber];
            g.cmp(g.a, bn);
            g.y = g.dec(y);
            if g.c {
                continue;
            }
            g.y = g.inc(g.y);
        }
        try SetMarker_plus6(g);
        break;
    }
    g.y = g.nz(g.m[S.V]);
    try gcol13(g);
}

func gcol12(_ g: GameState) throws {
    let vtr = g.m[S.vergeTopRight];
    g.cmp(g.y, vtr);
    if g.c {
        try gcol6(g);
        return;
    }
    let rs = g.nz(g.m[S.rightSegment &+ as_usize(g.y)]);
    g.x = rs;
    if g.n {
        try gcol14(g);
        return;
    }
    try SetMarker(g);
    try gcol13(g);
}

func gcol13(_ g: GameState) throws {
    let vdr = g.nz(g.m[S.vergeDataRight &- 1 &+ as_usize(g.x)]);
    let x = g.nz(vdr & 3);
    g.x = x;
    g.a = g.nz(g.m[S.colourPalette &+ as_usize(x)]);
}

func gcol14(_ g: GameState) throws {
    g.a = g.nz(g.x);
    let x = g.nz(g.a & 0x7F);
    g.a = x;
    g.x = x;
    try gcol13(g);
}

/// Fill the track view in the screen buffer with the fence (sky pixels above
/// the horizon, grass below), as when the car crashes into it.
func DrawFence(_ g: GameState) throws {
    fence(g);
    g.m[S.playerMoving] = 0;
    g.m[S.T] = 0;
    g.m[S.P] = 0;
    var x: UInt8
    var y = g.y;
    var a = g.nz(as_u8((S.dashData >> 8)));
    g.m[S.Q] = a;
    while true {
        x = g.nz(g.m[S.T]);
        g.cmp(x, 40);
        if g.z {
            break;
        }
        a = g.nz(g.m[S.dashDataOffset &+ as_usize(x)]);
        g.m[S.U] = a;
        y = 70;
        x = 3;
        while true {
            let hl = g.m[S.horizonLine];
            g.cmp(y, hl);
            a = 0;
            if g.c {
                a = g.nz(g.m[S.fencePixelsSky &+ as_usize(x)]);
            }
            if !g.c || a == 0 {
                a = g.nz(g.m[S.fencePixelsGrass &+ as_usize(x)]);
            }
            let paddr = (ptr(g.m, S.P) &+ as_usize(y)) & 0xFFFF;
            g.m[paddr] = a;
            g.m[S.tyreRightEdge &+ as_usize(y)] = a;
            g.m[S.dashRightEdge &+ as_usize(y)] = a;
            x = g.dec(x);
            if g.n {
                x = 3;
            }
            y = g.dec(y);
            let uv = g.m[S.U];
            g.cmp(y, uv);
            if g.z {
                break;
            }
        }
        let tv = g.m[S.T];
        g.m[S.T] = g.inc(tv);
        let pv = g.m[S.P] ^ 0x80;
        a = g.nz(pv);
        g.m[S.P] = a;
        if !g.n {
            let qv = g.m[S.Q];
            g.m[S.Q] = g.inc(qv);
            a = g.m[S.P];
        }
    }
    g.a = a;
    g.x = x;
    g.y = y;
}

