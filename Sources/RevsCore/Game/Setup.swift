import Foundation



let ZP_S: usize = S.S;
let TRACK_CHECKSUM_LOAD: usize = 0x7800;

/// Copy the page at &1200 (this routine, and SwapCode and MoveCode after it)
/// to &7900, and jump to the copy of SwapCode.
func Entry(_ g: GameState) throws {
    g.y = g.nz(0);
    while true {
        g.a = g.nz(g.m[0x1200 &+ as_usize(g.y)]);
        g.m[0x7900 &+ as_usize(g.y)] = g.a;
        g.y = g.inc(g.y);
        if g.z {
            break;
        }
    }
    g.cv.move_code_op = g.m[S.move2];
    g.cv.move_code_operand = g.m[S.move2 &+ 1];
    try SwapCode(g);
}

/// Disable ESCAPE, select the tape filing system, swap the track data
/// (loaded at trackLoad, &70DB) with the dashboard data at trackData
/// (&5300), counting the track data bytes off against the checksums, and
/// reset the machine if they do not come out at zero (else fall into MoveCode).
func SwapCode(_ g: GameState) throws {
    g.a = g.nz(200);
    g.x = g.nz(3);
    g.y = g.nz(0);
    g.osbyte();
    g.a = g.nz(140);
    g.x = g.nz(0);
    g.osbyte();
    g.a = g.nz(as_u8((S.trackData & 0xFF)));
    g.m[S.P] = g.a;
    g.a = g.nz(as_u8((S.trackData >> 8)));
    g.m[S.Q] = g.a;
    g.a = g.nz(as_u8((S.trackLoad & 0xFF)));
    g.m[S.R] = g.a;
    g.a = g.nz(as_u8((S.trackLoad >> 8)));
    g.m[ZP_S] = g.a;
    g.y = g.nz(0);
    while true {
        let sr = (((as_usize(g.m[S.R])) | ((as_usize(g.m[ZP_S])) << 8)) &+ as_usize(g.y)) & 0xFFFF;
        let qp = (((as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8)) &+ as_usize(g.y)) & 0xFFFF;
        g.a = g.nz(g.m[sr]);
        let pushed = g.a;
        g.a = g.nz(g.m[qp]);
        g.m[sr] = g.a;
        g.a = g.nz(pushed);
        g.m[qp] = g.a;
        g.a = g.nz(g.a & 3);
        g.x = g.nz(g.a);
        g.m[TRACK_CHECKSUM_LOAD &+ as_usize(g.x)] = g.dec(g.m[TRACK_CHECKSUM_LOAD &+ as_usize(g.x)]);
        g.y = g.inc(g.y);
        if g.z {
            g.m[S.Q] = g.inc(g.m[S.Q]);
            g.m[ZP_S] = g.inc(g.m[ZP_S]);
        }
        g.cmp(g.y, 0x25);
        if !g.z {
            continue;
        }
        g.a = g.nz(g.m[ZP_S]);
        g.cmp(g.a, 0x77);
        if !g.z {
            continue;
        }
        break;
    }
    g.x = g.nz(3);
    while true {
        g.a = g.nz(g.m[TRACK_CHECKSUM_LOAD &+ as_usize(g.x)]);
        if !g.z {
            let target = (as_usize(g.m[0xFFFC])) | ((as_usize(g.m[0xFFFD])) << 8);
            try g.jump(target, g.s);
        }
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    try MoveCode(g);
}

/// Work through the five blocks in the block tables from the last to the
/// first, copying each to its run address, except the first, which is
/// zeroed. Then jump to SetupGame.
func MoveCode(_ g: GameState) throws {
    g.x = g.nz(4);
    g.y = g.nz(0);
    while true {
        let xi = as_usize(g.x);
        g.a = g.nz(g.m[S.blockStartLo &+ xi]);
        g.m[S.P] = g.a;
        g.a = g.nz(g.m[S.blockStartHi &+ xi]);
        g.m[S.Q] = g.a;
        g.a = g.nz(g.m[S.blockToLo &+ xi]);
        g.m[S.R] = g.a;
        g.a = g.nz(g.m[S.blockToHi &+ xi]);
        g.m[ZP_S] = g.a;
        while true {
            let op = g.cv.move_code_op;
            let operand = g.cv.move_code_operand;
            if op == 0xB1 && as_usize(operand) == S.P {
                let pq = (((as_usize(g.m[S.P])) | ((as_usize(g.m[S.Q])) << 8)) &+ as_usize(g.y))
                    & 0xFFFF;
                g.a = g.nz(g.m[pq]);
            } else if op == 0xA9 {
                g.a = g.nz(operand);
            } else {
                fatalError("MoveCode: unexpected instruction &\(op) &\(operand) at move2");
            }
            let rs =
                (((as_usize(g.m[S.R])) | ((as_usize(g.m[ZP_S])) << 8)) &+ as_usize(g.y)) & 0xFFFF;
            g.m[rs] = g.a;
            g.m[S.P] = g.inc(g.m[S.P]);
            if g.z {
                g.m[S.Q] = g.inc(g.m[S.Q]);
            }
            g.m[S.R] = g.inc(g.m[S.R]);
            if g.z {
                g.m[ZP_S] = g.inc(g.m[ZP_S]);
            }
            g.a = g.nz(g.m[S.P]);
            g.cmp(g.a, g.m[S.blockEndLo &+ xi]);
            if !g.z {
                continue;
            }
            g.a = g.nz(g.m[S.Q]);
            g.cmp(g.a, g.m[S.blockEndHi &+ xi]);
            if !g.z {
                continue;
            }
            break;
        }
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
        if !g.z {
            continue;
        }
        g.a = g.nz(g.m[S.ldaZero]);
        g.cv.move_code_op = g.a;
        g.a = g.nz(g.m[S.ldaZero &+ 1]);
        g.cv.move_code_operand = g.a;
    }
    try SetupGame(g);
}

/// Disable cursor editing, change to mode 7, zero the ten bytes from
/// configStop and the line buffer size, set the volume to medium, note the
/// stack pointer for restarting the game, call the track's hook code, and
/// fall into MainLoop.
func SetupGame(_ g: GameState) throws {
    g.cv.load_from_mem(g.m);
    g.a = g.nz(4);
    g.y = g.nz(0);
    g.x = g.nz(1);
    g.osbyte();
    try g.jsr(SetScreenMode7);
    g.x = g.nz(9);
    g.a = g.nz(0);
    g.m[S.lineBufferSize] = g.a;
    let target = (as_usize(g.code(S.setp1 &+ 1))) | ((as_usize(g.code(S.setp1 &+ 2))) << 8);
    while true {
        g.m[(target &+ as_usize(g.x)) & 0xFFFF] = g.a;
        g.x = g.dec(g.x);
        if g.n {
            break;
        }
    }
    g.a = g.nz(246);
    g.m[S.volumeLevel] = g.a;
    g.x = g.nz(g.s);
    g.m[S.startingStack] = g.x;
    try g.jsr(CallTrackHook);
    separate(g);
    try MainLoop(g);
}

/// The track file's three bytes of hook code, swapped in by SwapCode.
func CallTrackHook(_ g: GameState) throws {
    let op = g.code(S.CallTrackHook);
    if op == 0x4C {
        let target = as_usize(g.code16(S.CallTrackHook &+ 1));
        try jump_to(g, target);
    } else if op != 0x60 {
        fatalError("CallTrackHook: unknown hook code &\(op)");
    }
}

