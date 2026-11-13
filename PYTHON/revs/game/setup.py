"""Category: Setup.

The boot code: it runs once, from the first instruction of the loaded binary
(Entry, at &1200) to the fall into MainLoop. It moves the code it runs into
place, so none of it is trapped like the other routines (after the boot, &1200
is the middle of BuildPlayerCar and &7900 is other data): Harness.boot()
traps Entry alone before the first instruction, and installs the other traps
once the boot has reached MainLoop (see harness.py).
"""

from ..harness import routine
from .. import symbols as S
from ..symbols import P, Q, R
from .screen_mode import SetScreenMode7

ZP_S = S.S                                  # (S R): zero page &73 (S is symbols)

# The track file's checksums at its load address: the source's constant
# trackChecksum = &7800 (the label .trackChecksum, &5A25, is where they end up)
TRACK_CHECKSUM_LOAD = 0x7800


@routine(boot=True)
def Entry(g):
    """Copy the page at &1200 (this routine, and SwapCode and MoveCode
    after it) to &7900, and jump to the copy of SwapCode."""
    m = g.m
    g.y = g.nz(0)
    while True:                             # entr1
        g.a = g.nz(m[0x1200 + g.y])
        m[0x7900 + g.y] = g.a
        g.y = g.inc(g.y)
        if g.z:
            break
    SwapCode(g)                             # JMP SwapCode


@routine(boot=True)
def SwapCode(g):
    """Disable ESCAPE, select the tape filing system, swap the track data
    (loaded at trackLoad, &70DB) with the dashboard data at trackData
    (&5300), counting the track data bytes off against the checksums, and
    reset the machine if they do not come out at zero (else fall into
    MoveCode)."""
    m = g.m
    g.a = g.nz(200)                         # OSBYTE 200: ESCAPE off, BREAK clears memory
    g.x = g.nz(3)
    g.y = g.nz(0)
    g.osbyte()
    g.a = g.nz(140)                         # OSBYTE 140: *TAPE
    g.x = g.nz(0)
    g.osbyte()
    g.a = m[P] = g.nz(S.trackData & 0xFF)   # (Q P) = trackData
    g.a = m[Q] = g.nz(S.trackData >> 8)
    g.a = m[R] = g.nz(S.trackLoad & 0xFF)   # (S R) = trackLoad
    g.a = m[ZP_S] = g.nz(S.trackLoad >> 8)
    g.y = g.nz(0)
    while True:                             # swap1
        sr = (m[R] | (m[ZP_S] << 8)) + g.y
        qp = (m[P] | (m[Q] << 8)) + g.y
        g.a = g.nz(m[sr & 0xFFFF])
        pushed = g.a                        # PHA
        g.a = g.nz(m[qp & 0xFFFF])
        m[sr & 0xFFFF] = g.a
        g.a = g.nz(pushed)                  # PLA
        m[qp & 0xFFFF] = g.a
        g.a = g.nz(g.a & 3)
        g.x = g.nz(g.a)
        m[TRACK_CHECKSUM_LOAD + g.x] = g.dec(m[TRACK_CHECKSUM_LOAD + g.x])
        g.y = g.inc(g.y)
        if g.z:
            m[Q] = g.inc(m[Q])
            m[ZP_S] = g.inc(m[ZP_S])
        g.cmp(g.y, 0x25)                    # swap2
        if not g.z:
            continue
        g.a = g.nz(m[ZP_S])
        g.cmp(g.a, 0x77)
        if not g.z:
            continue
        break
    g.x = g.nz(3)
    while True:                             # swap3
        g.a = g.nz(m[TRACK_CHECKSUM_LOAD + g.x])
        if not g.z:
            # swap4: JMP (&FFFC), reset the machine
            g.jump(m[0xFFFC] | (m[0xFFFD] << 8), g.s)
        g.x = g.dec(g.x)
        if g.n:
            break
    MoveCode(g)                             # BMI MoveCode (always: N is set)


@routine(boot=True)
def MoveCode(g):
    """Work through the five blocks in the block tables from the last to the
    first, copying each to its run address, except the first, which is
    zeroed: the copy instruction at move2 is rewritten to LDA #0 for it.
    Then jump to SetupGame."""
    m = g.m
    g.x = g.nz(4)
    g.y = g.nz(0)
    while True:                             # move1
        g.a = m[P] = g.nz(m[S.blockStartLo + g.x])
        g.a = m[Q] = g.nz(m[S.blockStartHi + g.x])
        g.a = m[R] = g.nz(m[S.blockToLo + g.x])
        g.a = m[ZP_S] = g.nz(m[S.blockToHi + g.x])
        while True:                         # move2
            # The instruction here is LDA (P),Y, or LDA #0 once rewritten
            op, operand = g.cv.move_code_op, g.cv.move_code_operand
            if op == 0xB1 and operand == P:
                g.a = g.nz(m[((m[P] | (m[Q] << 8)) + g.y) & 0xFFFF])
            elif op == 0xA9:
                g.a = g.nz(operand)
            else:
                raise RuntimeError(f"MoveCode: unexpected instruction &{op:02X} &{operand:02X} "
                                   f"at move2")
            m[((m[R] | (m[ZP_S] << 8)) + g.y) & 0xFFFF] = g.a      # STA (R),Y
            m[P] = g.inc(m[P])
            if g.z:
                m[Q] = g.inc(m[Q])
            m[R] = g.inc(m[R])                                      # move3
            if g.z:
                m[ZP_S] = g.inc(m[ZP_S])
            g.a = g.nz(m[P])                                        # move4
            g.cmp(g.a, m[S.blockEndLo + g.x])
            if not g.z:
                continue
            g.a = g.nz(m[Q])
            g.cmp(g.a, m[S.blockEndHi + g.x])
            if not g.z:
                continue
            break
        g.x = g.dec(g.x)
        if g.n:
            break                           # move5
        if not g.z:
            continue
        g.a = g.cv.move_code_op = g.nz(m[S.ldaZero])    # move2 becomes LDA #0
        g.a = g.cv.move_code_operand = g.nz(m[S.ldaZero + 1])
        # JMP move1
    SetupGame(g)                            # JMP SetupGame


@routine(boot=True)
def SetupGame(g):
    """Disable cursor editing, change to mode 7, zero the ten bytes from
    configStop and the line buffer size, set the volume to medium, note the
    stack pointer for restarting the game, call the track's hook code, and
    fall into MainLoop."""
    m = g.m
    g.a = g.nz(4)                           # OSBYTE 4: cursor editing off
    g.y = g.nz(0)
    g.x = g.nz(1)
    g.osbyte()
    g.jsr(SetScreenMode7)
    g.x = g.nz(9)
    g.a = m[S.lineBufferSize] = g.nz(0)
    # setp1: STA configStop,X (the operand is read from the code, as the
    # source says the address in this instruction gets modified)
    target = g.code(S.setp1 + 1) | (g.code(S.setp1 + 2) << 8)
    while True:
        m[(target + g.x) & 0xFFFF] = g.a
        g.x = g.dec(g.x)
        if g.n:
            break
    g.a = m[S.volumeLevel] = g.nz(246)      # -10: medium
    g.x = g.nz(g.s)                         # TSX
    m[S.startingStack] = g.x
    g.jsr(CallTrackHook)
    g.jump(S.MainLoop, g.s)                 # (falls into MainLoop)


@routine(boot=True)
def CallTrackHook(g):
    """The track file's three bytes of hook code, swapped in by SwapCode.
    Silverstone's are RTS : NOP : NOP; the extra tracks' are JMP
    ModifyGameCode (revs/game/extra_tracks.py)."""
    op = g.code(S.CallTrackHook)
    if op == 0x4C:
        from . import extra_tracks
        extra_tracks.jump_to(g, g.code16(S.CallTrackHook + 1))
    elif op != 0x60:
        raise RuntimeError(f"CallTrackHook: unknown hook code &{op:02X}")
    # RTS

