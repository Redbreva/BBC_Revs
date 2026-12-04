import Foundation

// Category: Drawing objects (cars, signs and corner markers).
// Transliterated from `PYTHON/revs/game/objects.py`.



func half_edge(_ g: GameState, _ value: u8) throws -> u8 {
    g.a = g.nz(value);
    if g.n {
        g.c = true;
        g.a = g.ror(g.a);
        g.a = g.adc(g.a, 0);
    } else {
        g.a = g.lsr(g.a);
    }
    g.c = false;
    let xpc = g.m[S.xPixelCoord];
    return g.adc(g.a, xpc)
}

func draw29(_ g: GameState) throws {
    let pbn = g.nz(g.m[S.prevBlockNumber]);
    g.a = pbn;
    g.cmp(pbn, 40);
    if g.c {
        g.a = g.nz(0xFF);
        g.m[S.prevBlockNumber] = g.a;
    }
    try draw30(g);
}

func draw30(_ g: GameState) throws {
    let bn = g.nz(g.m[S.blockNumber]);
    g.c = false;
    let pbn = g.m[S.prevBlockNumber];
    g.a = g.sbc(bn, pbn);
    if g.z || g.n {
        return;
    }
    g.x = g.nz(g.a);
    try g.jsr(FillInsideObject);
}

func ptr(_ g: GameState) -> usize {
    (as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8)
}

/// Draw one edge of an object part into the screen buffer (`Y`: `0` extra edge,
/// `1` left edge, `2` right edge), with fill colour from `A`.
func DrawObjectEdge(_ g: GameState) throws {
    g.m[S.J] = g.y;
    let roe = g.nz(g.m[S.rightOfEdge]);
    g.x = roe;
    g.m[S.leftOfEdge] = roe;
    g.x = g.nz(g.a & 3);
    let pal = g.nz(g.m[S.objectPalette &+ as_usize(g.x)]);
    g.m[S.rightOfEdge] = pal;
    let bn = g.nz(g.m[S.blockNumber]);
    g.m[S.prevBlockNumber] = bn;
    let cd = g.nz(g.m[S.colourData] & 0b0000_1100);
    let cd1 = g.lsr(cd);
    g.a = g.lsr(cd1);
    g.x = g.nz(g.a);
    let ep = g.nz(g.m[S.objectPalette &+ as_usize(g.x)]);
    g.m[S.edgePixel] = ep;
    g.a = g.nz(0);
    g.m[S.P] = 0;
    g.cmp(g.y, 1);
    let work_out_next: Bool
    if g.z {
        let te = g.m[S.thisEdge];
        let he = try half_edge(g, te);
        g.m[S.thisEdge] = he;
        let s1 = g.lsr(he);
        let b = g.lsr(s1);
        g.m[S.blockNumber] = b;
        g.a = b;
        work_out_next = true
    } else {
        let nbn = g.nz(g.m[S.nextBlockNumber]);
        g.m[S.blockNumber] = nbn;
        let nec = g.nz(g.m[S.nextEdgeCoord]);
        g.m[S.thisEdge] = nec;
        g.a = nec;
        g.cmp(g.y, 0);
        work_out_next = g.z
    }
    if work_out_next {
        let ne = g.m[S.nextEdge];
        let he = try half_edge(g, ne);
        g.m[S.nextEdgeCoord] = he;
        let s1 = g.lsr(he);
        let nb = g.lsr(s1);
        g.m[S.nextBlockNumber] = nb;
        g.a = nb;
    }

    g.a = g.nz(g.m[S.blockNumber]);
    g.cmp(g.a, 20);
    let tv = g.m[S.T];
    g.m[S.T] = g.rol(tv);
    g.a = g.lsr(g.a);
    let pv = g.m[S.P];
    g.m[S.P] = g.ror(pv);
    g.c = false;
    g.a = g.adc(g.a, as_u8((S.dashData >> 8)));
    g.m[S.Q] = g.a;
    g.a = g.nz(g.m[S.P]);
    g.cv.object_fill_block = (as_u16(g.a)) | ((as_u16(g.m[S.Q])) << 8);
    g.x = g.nz(g.m[S.blockNumber]);
    g.cmp(g.x, 40);
    if g.c {
        try draw32(g);
        return;
    }
    g.a = g.nz(g.m[S.bottomTrackLine]);
    let ddo = g.m[S.dashDataOffset &+ as_usize(g.x)];
    g.cmp(g.a, ddo);
    if !g.c {
        g.a = g.nz(g.m[S.dashDataOffset &+ as_usize(g.x)]);
    }
    g.m[S.blockOffset] = g.a;
    let ttl = g.m[S.topTrackLine];
    g.cmp(g.a, ttl);
    if g.c {
        g.cmp(g.y, 1);
        if g.z {
            return;
        }
        try draw29(g);
        return;
    }

    g.a = g.nz(g.m[S.colourData] & 0b0001_0000);
    if !g.z {
        g.a = g.nz(g.y);
        if !g.z {
            let xt = g.nz(g.a ^ g.m[S.T]);
            g.a = g.nz(xt & 1);
            if !g.z {
                g.a = g.nz(g.m[S.colourData] & 0b0000_0011);
                g.x = g.nz(g.a);
                g.a = g.nz(g.m[S.objectPalette &+ as_usize(g.x)]);
                g.m[S.edgePixel] = g.a;
            }
        }
    }
    g.a = g.nz(g.m[S.thisEdge] & 3);
    g.x = g.nz(g.a);
    let ymask = g.nz(g.m[S.yLookupLo &+ 8 &+ as_usize(g.x)] ^ 0xFF);
    g.a = g.nz(ymask & g.m[S.edgePixel]);
    g.m[S.edgePixel] = g.a;
    g.cmp(g.y, 1);
    if !g.c {
        let ptl = g.nz(g.m[S.pixelsToLeft &+ as_usize(g.x)] & g.m[S.leftOfEdge]);
        g.m[S.T] = ptl;
        let per = g.nz(g.m[S.rightOfEdge] & g.m[S.pixelsEdgeRight &+ as_usize(g.x)]);
        let or_t = g.nz(per | g.m[S.T]);
        let masked = g.nz(or_t & g.m[S.yLookupLo &+ 8 &+ as_usize(g.x)]);
        g.a = g.nz(masked | g.m[S.edgePixel]);
        g.m[S.I] = g.a;
        g.a = g.nz(g.m[S.prevEdgeInByte]);
        if !g.z {
            g.a = g.nz(0);
            g.m[S.prevEdgeInByte] = 0;
            g.a = g.nz(g.m[S.edgePixelMask]);
            g.m[S.L] = g.a;
            let inv = g.nz(g.a ^ 0xFF);
            g.a = g.nz(inv & g.m[S.I]);
            try draw17(g);
            return;
        }
        g.x = g.nz(g.m[S.blockNumber]);
        let nbn = g.m[S.nextBlockNumber];
        g.cmp(g.x, nbn);
        if g.z {
            g.a = g.nz(g.m[S.I]);
            g.m[S.rightOfEdge] = g.a;
            try draw29(g);
            return;
        }
        g.a = g.nz(g.m[S.I]);
        if g.z {
            g.a = g.nz(0x55);
        }
        g.y = g.nz(g.m[S.topTrackLine]);
        try DrawEdge(g);
        return;
    }
    if g.z {
        g.a = g.nz(g.m[S.pixelsToLeft &+ as_usize(g.x)]);
        g.m[S.L] = g.a;
        let inv = g.nz(g.a ^ 0xFF);
        let m1 = g.nz(inv & g.m[S.rightOfEdge]);
        let m2 = g.nz(m1 & g.m[S.yLookupLo &+ 8 &+ as_usize(g.x)]);
        g.a = g.nz(m2 | g.m[S.edgePixel]);
        try draw17(g);
        return;
    }
    g.a = g.nz(g.m[S.edgePixelMask] | g.m[S.pixelsToRight &+ as_usize(g.x)]);
    g.m[S.L] = g.a;
    let inv = g.nz(g.a ^ 0xFF);
    let m1 = g.nz(inv & g.m[S.leftOfEdge]);
    let m2 = g.nz(m1 & g.m[S.yLookupLo &+ 8 &+ as_usize(g.x)]);
    g.a = g.nz(m2 | g.m[S.edgePixel]);
    try draw19(g);
}

func draw17(_ g: GameState) throws {
    g.x = g.nz(g.m[S.blockNumber]);
    let nbn = g.m[S.nextBlockNumber];
    g.cmp(g.x, nbn);
    if !g.z {
        try draw19(g);
        return;
    }
    g.m[S.rightOfEdge] = g.a;
    g.a = g.nz(g.m[S.L]);
    g.m[S.edgePixelMask] = g.a;
    let peib = g.m[S.prevEdgeInByte];
    g.m[S.prevEdgeInByte] = g.ror(peib);
}

func draw19(_ g: GameState) throws {
    g.m[S.I] = g.a;
    if g.z {
        g.a = g.nz(0x55);
    }
    g.m[S.WW] = g.a;
    g.a = g.nz(0);
    g.m[S.edgePixelMask] = 0;
    g.y = g.nz(g.m[S.blockOffset]);
    let base = ptr(g);
    g.a = g.nz(g.m[(base &+ as_usize(g.y)) & 0xFFFF]);
    g.m[S.W] = g.a;
    g.a = g.nz(0xAA);
    g.m[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
    g.y = g.nz(g.m[S.topTrackLine]);

    enum Step {
        case Draw21
        case Draw24
        case Draw25
        case Draw28
    }
    var step = Step.Draw24;
    while true {
        if step == Step.Draw21 {
            g.cmp(g.a, 0x55);
            if g.z {
                g.a = g.nz(0);
            }
            let al = g.nz(g.a & g.m[S.L]);
            g.a = g.nz(al | g.m[S.I]);
            if g.z {
                g.a = g.nz(0x55);
            }
            g.m[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
            g.y = g.dec(g.y);
            step = Step.Draw24;
        }
        if step == Step.Draw24 {
            g.a = g.nz(g.m[(base &+ as_usize(g.y)) & 0xFFFF]);
            step = (g.a != 0 ? Step.Draw28 : Step.Draw25);
        }
        if step == Step.Draw25 {
            try g.jsr(GetColour);
            let al = g.nz(g.a & g.m[S.L]);
            g.a = g.nz(al | g.m[S.I]);
            if g.z {
                g.a = g.nz(0x55);
            }
            while true {
                g.m[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
                g.y = g.dec(g.y);
                let ldx = as_usize(g.cv.object_fill_block);
                g.x = g.nz(g.m[(ldx &+ as_usize(g.y)) & 0xFFFF]);
                if !g.z {
                    break;
                }
            }
            g.a = g.nz(g.x);
            step = Step.Draw28;
        }
        if step == Step.Draw28 {
            g.cmp(g.a, 0xAA);
            if !g.z {
                step = Step.Draw21;
                continue;
            }
            g.a = g.nz(0);
            g.m[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
            let bo = g.m[S.blockOffset];
            g.cmp(g.y, bo);
            if !g.z {
                step = Step.Draw25;
                continue;
            }
            break;
        }
    }
    g.a = g.nz(g.m[S.W]);
    g.m[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
    g.x = g.nz(g.m[S.J]);
    g.cmp(g.x, 1);
    if g.z {
        return;
    }
    let bn = g.m[S.blockNumber];
    g.m[S.blockNumber] = g.inc(bn);
    try g.jsr(FillAfterObject);
    let bn_2 = g.m[S.blockNumber];
    g.m[S.blockNumber] = g.dec(bn_2);
    try draw29(g);
}

func draw32(_ g: GameState) throws {
    g.y = g.nz(g.m[S.J]);
    g.cmp(g.y, 1);
    if g.z {
        return;
    }
    g.a = g.nz(g.m[S.prevBlockNumber]);
    g.cmp(g.a, 40);
    if g.c {
        return;
    }
    g.a = g.nz(40);
    g.m[S.blockNumber] = g.a;
    try draw30(g);
}

/// Draw the edge byte `A` down the dash data block at `(Q P)` from track
/// line `Y` to `blockOffset`, overwriting what is there.
func DrawEdge(_ g: GameState) throws {
    let base = ptr(g);
    while true {
        let bo = g.m[S.blockOffset];
        g.cmp(g.y, bo);
        if g.z {
            break;
        }
        g.m[(base &+ as_usize(g.y)) & 0xFFFF] = g.a;
        g.y = g.dec(g.y);
    }
    try draw29(g);
}

/// Draw the scaled object whose parts start at index `MM` into the screen buffer.
func DrawObjectEdges(_ g: GameState) throws {
    g.y = g.nz(g.m[S.MM]);
    enum Step {
        case Drob1
        case Drob5
        case Drob6
        case Drob9
        case Drob10
    }
    var step = Step.Drob1;
    while true {
        if step == Step.Drob1 {
            g.a = g.nz(g.m[S.colourPalette]);
            g.m[S.rightOfEdge] = g.a;
            g.a = g.nz(0);
            g.m[S.prevEdgeInByte] = 0;
            g.m[S.edgePixelMask] = 0;
            g.x = g.nz(g.m[S.objectTop &+ as_usize(g.y)]);
            g.c = false;
            let ss = g.nz(g.m[S.scaledScaffold &+ as_usize(g.x)]);
            let ypc = g.m[S.yPixelCoord];
            g.a = g.adc(ss, ypc);
            if g.n {
                step = Step.Drob9;
                continue;
            }
            g.cmp(g.a, 80);
            if g.c {
                g.a = g.nz(79);
            }
            g.m[S.topTrackLine] = g.a;
            g.x = g.nz(g.m[S.objectBottom &+ as_usize(g.y)]);
            g.c = false;
            let ss_b = g.nz(g.m[S.scaledScaffold &+ as_usize(g.x)]);
            let ypc_2 = g.m[S.yPixelCoord];
            g.a = g.adc(ss_b, ypc_2);
            var low = g.n;
            if !low {
                let ltl = g.m[S.lowestTrackLine];
                g.cmp(g.a, ltl);
                low = !g.c;
            }
            if low {
                g.a = g.nz(g.m[S.lowestTrackLine]);
            }
            let ttl = g.m[S.topTrackLine];
            g.cmp(g.a, ttl);
            if g.c {
                step = Step.Drob9;
                continue;
            }
            g.m[S.bottomTrackLine] = g.a;
            g.x = g.nz(g.m[S.objectLeft &+ as_usize(g.y)]);
            g.a = g.nz(g.m[S.scaledScaffold &+ as_usize(g.x)]);
            g.m[S.thisEdge] = g.a;
            g.x = g.nz(g.m[S.objectRight &+ as_usize(g.y)]);
            g.a = g.nz(g.m[S.scaledScaffold &+ as_usize(g.x)]);
            g.m[S.nextEdge] = g.a;
            g.a = g.nz(g.m[S.objectColour &+ as_usize(g.y)]);
            g.m[S.colourData] = g.a;
            g.m[S.thisObjectIndex] = g.y;
            object_part(g);
            g.y = g.nz(1);
            try g.jsr(DrawObjectEdge);
            step = Step.Drob5;
        }
        if step == Step.Drob5 {
            let cd = g.m[S.colourData];
            g.bit(g.a, cd);
            if g.n {
                step = Step.Drob10;
            } else {
                g.a = g.nz(0);
                g.y = g.nz(2);
                try g.jsr(DrawObjectEdge);
                let cd = g.m[S.colourData];
                g.bit(g.a, cd);
                if g.v {
                    return;
                }
                g.y = g.nz(g.m[S.thisObjectIndex]);
                step = Step.Drob6;
            }
        }
        if step == Step.Drob6 {
            g.y = g.inc(g.y);
            step = Step.Drob1;
            continue;
        }
        if step == Step.Drob9 {
            g.a = g.nz(g.m[S.objectColour &+ as_usize(g.y)]);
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
            step = Step.Drob6;
            continue;
        }
        if step == Step.Drob10 {
            let toi = g.nz(g.m[S.thisObjectIndex]);
            g.y = g.inc(toi);
            g.m[S.thisObjectIndex] = g.y;
            g.x = g.nz(g.m[S.objectLeft &+ as_usize(g.y)]);
            g.a = g.nz(g.m[S.scaledScaffold &+ as_usize(g.x)]);
            g.m[S.nextEdge] = g.a;
            g.a = g.nz(g.m[S.objectRight &+ as_usize(g.y)]);
            g.m[S.colourData] = g.a;
            object_extra_edge(g);
            g.y = g.nz(0);
            try g.jsr(DrawObjectEdge);
            g.y = g.nz(g.m[S.thisObjectIndex]);
            g.x = g.nz(g.m[S.objectTop &+ as_usize(g.y)]);
            g.a = g.nz(g.m[S.scaledScaffold &+ as_usize(g.x)]);
            g.m[S.nextEdge] = g.a;
            g.a = g.nz(g.m[S.objectColour &+ as_usize(g.y)]);
            g.m[S.colourData] = g.a;
            object_extra_edge(g);
            g.y = g.nz(0);
            try g.jsr(DrawObjectEdge);
            step = Step.Drob5;
        }
    }
}

/// Draw object type `objectType` (`X` = object/driver number) into the screen buffer.
func DrawObject(_ g: GameState) throws {
    drawn_object(g);
    g.m[S.T] = g.x;
    g.x = g.nz(3);
    while true {
        g.a = g.nz(g.m[S.colourPalette &+ as_usize(g.x)]);
        g.m[S.objectPalette &+ as_usize(g.x)] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.a = g.nz(0b1111_0000);
    g.m[S.colourPalette &+ 2] = g.a;
    g.a = g.nz(g.m[S.T]);
    g.cmp(g.a, 23);
    if !g.z {
        g.cmp(g.a, 20);
        if g.c {
            g.x = g.nz(g.m[S.positionAhead]);
            g.a = g.nz(g.m[S.driversInOrder &+ as_usize(g.x)]);
        }
        g.x = g.nz(g.a & 3);
        g.a = g.nz(g.m[S.colourPalette &+ as_usize(g.x)]);
        g.m[S.objectPalette &+ 1] = g.a;
    }
    g.x = g.nz(0);
    g.m[S.scaleDown] = 0;
    g.a = g.nz(g.m[S.scaleUp]);
    let htw = g.m[S.horizonTrackWidth];
    g.cmp(g.a, htw);
    if !g.c {
        if g.code(S.dobj4 &- 2) == 0xA2 {
            g.x = g.nz(g.cv.object_horizon_line);
        } else {
            g.x = g.nz(g.m[S.horizonLine]);
        }
    }
    g.m[S.lowestTrackLine] = g.x;
    g.cmp(g.a, 64);
    if !g.c {
        let a1 = g.asl(g.a);
        g.a = g.asl(a1);
        g.m[S.scaleUp] = g.a;
        g.a = g.nz(2);
        g.m[S.scaleDown] = g.a;
    }
    g.x = g.nz(g.m[S.objectType]);
    g.cmp(g.x, 10);
    if g.c {
        g.x = g.nz(9);
    }
    while true {
        g.m[S.thisObjectType] = g.x;
        let xi = as_usize(g.x);
        g.a = g.nz(g.m[S.scaffoldIndex &+ xi]);
        g.m[S.QQ] = g.a;
        g.a = g.nz(g.m[S.scaffoldIndex &+ 1 &+ xi]);
        g.m[S.II] = g.a;
        g.a = g.nz(g.m[S.objectIndex &+ xi]);
        g.m[S.MM] = g.a;
        try g.jsr(ScaleObject);
        if g.c {
            return;
        }
        try g.jsr(DrawObjectEdges);
        g.x = g.nz(g.m[S.objectType]);
        g.a = g.nz(g.m[S.thisObjectType]);
        g.cmp(g.a, 9);
        if !g.z {
            return;
        }
        g.a = g.nz(g.m[S.directionFacing]);
        if g.n {
            return;
        }
    }
}

/// Draw the car in race position `X` (falls into `DrawCarOrSign`).
func DrawCarInPosition(_ g: GameState) throws {
    g.m[S.xStoreDraw] = g.x;
    g.a = g.nz(g.m[S.driversInOrder &+ as_usize(g.x)]);
    g.x = g.nz(g.a);
    try DrawCarOrSign(g);
}

/// Draw object `X` if it is visible and within the field of view. `X` is restored from `xStoreDraw`.
func DrawCarOrSign(_ g: GameState) throws {
    g.a = g.nz(g.m[S.objectStatus &+ as_usize(g.x)]);
    if !g.n {
        g.a = g.nz(g.a & 0b0000_1111);
        g.m[S.objectType] = g.a;
        g.c = true;
        let oyl = g.m[S.objYawAngleLo &+ as_usize(g.x)];
        let pyl = g.m[S.playerYawAngleLo];
        g.m[S.T] = g.sbc(oyl, pyl);
        let oyh = g.m[S.objYawAngleHi &+ as_usize(g.x)];
        let pyh = g.m[S.playerYawAngleHi];
        g.a = g.sbc(oyh, pyh);
        let visible: Bool
        if g.n {
            g.cmp(g.a, 0xE0);
            visible = g.c
        } else {
            g.cmp(g.a, 32);
            visible = !g.c
        }
        if visible {
            let t = g.m[S.T];
            g.m[S.T] = g.asl(t);
            g.a = g.rol(g.a);
            let t_2 = g.m[S.T];
            g.m[S.T] = g.asl(t_2);
            g.a = g.rol(g.a);
            g.c = false;
            g.a = g.adc(g.a, 80);
            g.m[S.xPixelCoord] = g.a;
            g.a = g.nz(g.m[S.objectPitchAngle &+ as_usize(g.x)]);
            g.m[S.yPixelCoord] = g.a;
            g.a = g.nz(g.m[S.objectSize &+ as_usize(g.x)]);
            g.m[S.scaleUp] = g.a;
            try g.jsr(DrawObject);
        }
    }
    g.x = g.nz(g.m[S.xStoreDraw]);
}

/// Draw the visible corner markers, then empty the list.
func DrawCornerMarkers(_ g: GameState) throws {
    g.y = g.nz(0);
    while true {
        let mtd = g.m[S.markersToDraw];
        g.cmp(g.y, mtd);
        if g.z {
            break;
        }
        g.x = g.nz(g.m[S.markerListIndex &+ as_usize(g.y)]);
        g.m[S.markerNumber] = g.y;
        g.a = g.nz(g.m[S.markerData &+ as_usize(g.y)] & 0b0010_0000);
        if !g.z {
            g.a = g.nz(0b0000_1111);
            g.m[S.colourPalette &+ 2] = g.a;
        }
        g.a = g.nz(g.m[S.xMarkerHi &+ as_usize(g.y)]);
        g.m[S.U] = g.a;
        let xml = g.nz(g.m[S.xMarkerLo &+ as_usize(g.y)]);
        g.a = g.asl(xml);
        let u = g.m[S.U];
        g.m[S.U] = g.rol(u);
        g.m[S.T] = g.a;
        g.c = false;
        let xrl = g.m[S.xVergeRightLo &+ as_usize(g.x)];
        g.m[S.V] = g.adc(g.a, xrl);
        let xrh = g.nz(g.m[S.xVergeRightHi &+ as_usize(g.x)]);
        let uv = g.m[S.U];
        g.a = g.adc(xrh, uv);
        g.cmp(g.a, 24);
        var visible = !g.c;
        if !visible {
            g.cmp(g.a, 232);
            visible = g.c;
        }
        if visible {
            let vv = g.m[S.V];
            g.m[S.V] = g.asl(vv);
            g.a = g.rol(g.a);
            let vv_2 = g.m[S.V];
            g.m[S.V] = g.asl(vv_2);
            g.a = g.rol(g.a);
            g.c = false;
            g.a = g.adc(g.a, 80);
            g.m[S.xPixelCoord] = g.a;
            g.a = g.nz(g.m[S.yVergeRight &+ as_usize(g.x)]);
            g.m[S.yPixelCoord] = g.a;
            g.y = g.nz(2);
            while true {
                let tv = g.m[S.T];
                g.m[S.T] = g.asl(tv);
                let uv = g.m[S.U];
                g.m[S.U] = g.rol(uv);
                g.y = g.dec(g.y);
                if g.z {
                    break;
                }
            }
            g.a = g.nz(g.m[S.U]);
            if g.n {
                g.a = g.nz(g.a ^ 0xFF);
                g.c = false;
                g.a = g.adc(g.a, 1);
            }
            g.m[S.scaleUp] = g.a;
            g.a = g.nz(6);
            g.m[S.objectType] = g.a;
            try g.jsr(DrawObject);
        }
        g.a = g.nz(0b1111_0000);
        g.m[S.colourPalette &+ 2] = g.a;
        let mn = g.nz(g.m[S.markerNumber]);
        g.y = g.inc(mn);
    }
    g.a = g.nz(0);
    g.m[S.markersToDraw] = g.a;
}

/// Draw the cars from the back of the field to the front.
func DrawCars(_ g: GameState) throws {
    g.x = g.nz(g.m[S.currentPosition]);
    var first = !g.n;
    while true {
        if !first {
            try g.jsr(DrawCarInPosition);
        }
        first = false;
        try g.jsr(GetPositionBehind);
        let pa = g.m[S.positionAhead];
        g.cmp(g.x, pa);
        if g.z {
            break;
        }
    }
    g.x = g.nz(22);
    while true {
        g.m[S.xStoreDraw] = g.x;
        try g.jsr(DrawCarOrSign);
        g.x = g.dec(g.x);
        g.cmp(g.x, 20);
        if !g.c {
            break;
        }
    }
    g.x = g.nz(g.m[S.positionAhead]);
    try g.jsr(DrawCarInPosition);
}


