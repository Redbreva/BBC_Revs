"""Category: Screen buffer."""

from ..harness import routine
from .. import code_vars, scene, symbols as S
from ..picture import in_bitmap
from ..symbols import P, Q, R, T, U, V, UU, backgroundColour, dashDataOffset


def _ptr(m, zp):
    """The address held in the zero-page pair zp, zp + 1."""
    return m[zp] | (m[zp + 1] << 8)


@routine()
def CheckDashData(g):
    """Return C set if offset Y in dash data block UU points to dash data
    (Y <> dashDataOffset for the block), clear if not. A and X preserved."""
    m = g.m
    m[T], m[U] = g.a, g.x
    x = m[UU]
    g.cmp(g.nz(g.y), m[dashDataOffset + x])
    if g.z:
        g.c = 0
    g.a = g.nz(m[T])
    g.x = g.nz(m[U])


@routine()
def CopyDashData(g):
    """Copy the 41 dash data blocks from the game code to screen memory
    (A bit 7 clear) or back again (bit 7 set)."""
    m = g.m
    m[T] = g.a
    # The code parked in the blocks' tail ends carries the values it keeps
    # (revs/code_vars.py: carried)
    values = code_vars.carried(g.cv) if g.a & 0x80 else {}
    scr = g.scr
    for x in (3, 2, 1, 0):                  # (Q P) and (S R) from dashDataAddress
        a = m[P + x] = m[S.dashDataAddress + x]
    x = 0
    while True:
        y = 79
        a = g.nz(0)
        m[V] = 0
        while True:
            g.bit(a, m[T])
            run = (_ptr(m, R) + y) & 0xFFFF
            # the run address is the picture's (dashboard image) below &7B00,
            # the moving code's from there on (revs/picture.py)
            at = scr if in_bitmap(run) else m
            if not g.n:
                a = at[run] = m[(_ptr(m, P) + y) & 0xFFFF]
            a = m[(_ptr(m, P) + y) & 0xFFFF] = values.get(run, at[run])
            m[V] = g.inc(m[V])
            y = g.dec(y)
            a = y
            g.cmp(a, m[dashDataOffset + x])
            if g.z:
                break
        g.c = 1
        a = m[R] = g.sbc(m[R], m[V])
        if not g.c:
            m[S.S] = g.dec(m[S.S])
        g.c = 0
        a = m[P] = g.adc(m[P], 0x80)
        if g.c:
            m[Q] = g.inc(m[Q])
        x = g.inc(x)
        g.cmp(x, 41)
        if g.z:
            break
    g.a, g.x, g.y = a, x, y


@routine()
def SetMarker(g):
    """SetMarker+3 with A = the track line of verge buffer entry X."""
    g.a = g.nz(g.m[S.yVergeRight + g.x])
    SetMarker_plus3(g)


@routine("SetMarker", offset=3)
def SetMarker_plus3(g):
    """SetMarker+6 with track line A and upper limit Y."""
    g.m[V] = g.y
    g.y = g.nz(g.a)
    SetMarker_plus6(g)


@routine("SetMarker", offset=6)
def SetMarker_plus6(g):
    """If blockOffset <= Y < V and byte Y of the dash data block at (Q P) is
    zero, set it to the marker &AA. Returns Y = V."""
    m = g.m
    y = g.y
    g.cmp(y, m[V])
    if not g.c:
        g.cmp(y, m[S.blockOffset])
        if g.c:
            addr = (_ptr(m, P) + y) & 0xFFFF
            g.a = g.nz(m[addr])
            if g.a == 0:
                g.a = g.nz(0xAA)
                m[addr] = 0xAA
    g.y = g.nz(m[V])


@routine()
def ResetTrackLines(g):
    """Push the verge edges off screen on track lines 0 to horizonLine, and
    clear the background colour of all 80 track lines."""
    m = g.m
    x = m[S.horizonLine]
    while True:
        m[S.leftVergeStart + x] = 0x80
        m[S.leftTrackStart + x] = 0x80
        m[S.rightVergeStart + x] = 0x80
        m[S.rightGrassStart + x] = 0x80
        x = g.dec(x)
        if g.n:
            break
    x = 79
    while True:
        m[backgroundColour + x] = 0
        x = g.dec(x)
        if g.n:
            break
    g.a, g.x = 0, x


@routine()
def SetBackground(g):
    """Set the horizon line's background colour from whether the verges at
    the horizon are on screen, then give every track line without a colour
    the colour of the line above it (green on the first)."""
    m = g.m
    x = m[S.horizonListIndex]
    y = m[S.horizonLine]
    g.c = 0
    a = g.adc(m[S.xVergeLeftHi + x], 20)
    colour = 0x23
    if g.n:
        g.c = 0
        a = g.adc(m[S.xVergeRightHi + x], 20)
        if not g.n:
            colour = 0x20
    a = g.nz(colour)
    m[backgroundColour + y] = a
    a = g.nz(0x21)
    y = 79
    while True:
        # A carries over from line to line: an empty line takes the colour
        # of the last non-empty line above it
        x = g.nz(m[backgroundColour + y])
        if x:
            a = x
        m[backgroundColour + y] = a
        y = g.dec(y)
        if g.n:
            break
    g.a, g.x, g.y = a, x, y


def _draw_grass(g, ptr, op):
    m = g.m
    # op: DrawSegmentEdge switches these routines off (RTS) and on (CPX)
    if op == 0x60:                          # RTS: switched off
        return
    if op != 0xE0:
        raise RuntimeError(f"grass routine starts with &{op:02X}")
    g.cmp(g.x, 128)
    if g.z:
        g.cmp(g.y, 44)
        draw = True
        if not g.c:
            CheckDashData(g)
            draw = g.c
        if draw:
            x = g.nz(g.a)
            g.nz(0xFF)
            m[(_ptr(m, ptr) + g.y) & 0xFFFF] = 0xFF
            g.a = g.nz(x)
    g.x = g.nz(128)
    g.c = 0


@routine()
def DrawGrassRight(g):
    """If no pixel byte has been drawn (X = 128), draw a green byte on track
    line Y in the dash data block at (Q P), where the block has dash data
    there. Returns X = 128 and C clear; A is preserved."""
    _draw_grass(g, P, g.cv.grass_right_op)


@routine()
def DrawGrassLeft(g):
    """As DrawGrassRight, for the dash data block at (S R)."""
    _draw_grass(g, R, g.cv.grass_left_op)


@routine()
def GetColour(g):
    """Return in A the colour of the screen-buffer pixel byte on track line
    Y in dash data block blockNumber (at (Q P)), from the verge edges, the
    background colour and the verge data, inserting &AA markers into the
    dash data block where the drawing routine needs them."""
    m = g.m
    y = g.y
    g.cmp(y, m[S.horizonLine])
    if g.c and not g.z:                     # above the horizon: sky
        g.a = g.nz(m[S.horizonLine])
        SetMarker_plus3(g)
        g.a = g.nz(m[S.colourPalette + 1])
        return
    m[T] = g.nz(0)
    a = g.nz(m[S.blockNumber])
    for table in (S.leftVergeStart, S.leftTrackStart, S.rightVergeStart):
        g.cmp(a, m[table + y])
        m[T] = g.rol(m[T])
    g.cmp(a, m[S.rightGrassStart + y])
    a = g.rol(g.nz(m[T]))
    if a:
        # gcol7: which edges the byte lies beyond
        a = g.lsr(a)
        if g.c:
            return _gcol6(g)
        a = g.lsr(a)
        if g.c:
            return _gcol12(g)
        a = g.lsr(a)
        if g.c:
            g.a = g.nz(m[S.colourPalette])
            return
        return _gcol8(g)                    # (falls through in the original)
    a = g.nz(g.nz(m[backgroundColour + y]) & 0xEC)
    left = False
    for value in (0x40, 0x88, 0x04):
        g.cmp(a, value)
        if g.z:
            left = True
            break
    if left:
        if g.nz(g.nz(m[backgroundColour + y]) & 0x10):
            _gcol12(g)
        else:
            _gcol8(g)
    else:
        g.nz(m[S.rightGrassStart + y])
        if not g.n:
            _gcol12(g)
    y = g.y
    x = g.x = g.nz(g.nz(m[backgroundColour + y]) & 3)
    g.a = g.nz(m[S.colourPalette + x])


def _gcol6(g):
    g.a = g.nz(g.m[S.colourPalette + 3])


def _gcol8(g):
    """GetColour part 2 (the left verge), a subroutine in the original."""
    m = g.m
    g.cmp(g.y, m[S.vergeTopLeft])
    if g.c:
        return _gcol6(g)
    g.x = g.nz(m[S.leftSegment + g.y])
    if g.n:
        return _gcol14(g)
    SetMarker(g)
    while True:                             # gcol9
        y = g.y
        g.a = g.nz(m[(_ptr(m, P) + y) & 0xFFFF])
        if g.a:
            break
        g.a = g.nz(m[S.leftTrackStart + y])
        if not g.n:
            g.cmp(g.a, m[S.blockNumber])
            g.y = g.dec(y)
            if g.c:
                continue
            g.y = g.inc(g.y)
        SetMarker_plus6(g)
        break
    g.y = g.nz(m[V])
    _gcol13(g)


def _gcol12(g):
    """GetColour part 3 (the right verge), a subroutine in the original."""
    m = g.m
    g.cmp(g.y, m[S.vergeTopRight])
    if g.c:
        return _gcol6(g)
    g.x = g.nz(m[S.rightSegment + g.y])
    if g.n:
        return _gcol14(g)
    SetMarker(g)
    _gcol13(g)


def _gcol13(g):
    m = g.m
    x = g.x = g.nz(g.nz(m[S.vergeDataRight - 1 + g.x]) & 3)
    g.a = g.nz(m[S.colourPalette + x])


def _gcol14(g):
    g.a = g.nz(g.x)
    g.x = g.a = g.nz(g.a & 0x7F)
    _gcol13(g)


@routine()
def DrawFence(g):
    """Fill the track view in the screen buffer with the fence (sky pixels
    above the horizon, grass below), as when the car crashes into it."""
    scene.fence(g)
    m = g.m
    m[S.playerMoving] = m[T] = m[P] = 0
    x, y = g.x, g.y
    a = g.nz(S.dashData >> 8)
    m[Q] = a
    while True:
        x = g.nz(m[T])
        g.cmp(x, 40)
        if g.z:
            break
        m[U] = a = g.nz(m[dashDataOffset + x])
        y = 70
        x = 3
        while True:
            g.cmp(y, m[S.horizonLine])
            a = 0
            if g.c:
                a = g.nz(m[S.fencePixelsSky + x])
            if not g.c or a == 0:
                a = g.nz(m[S.fencePixelsGrass + x])
            m[(_ptr(m, P) + y) & 0xFFFF] = a
            m[S.tyreRightEdge + y] = a
            m[S.dashRightEdge + y] = a
            x = g.dec(x)
            if g.n:
                x = 3
            y = g.dec(y)
            g.cmp(y, m[U])
            if g.z:
                break
        m[T] = g.inc(m[T])
        a = m[P] = g.nz(m[P] ^ 0x80)
        if not g.n:
            m[Q] = g.inc(m[Q])
            a = m[P]
    g.a, g.x, g.y = a, x, y
