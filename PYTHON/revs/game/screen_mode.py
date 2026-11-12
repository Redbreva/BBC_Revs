"""Category: Screen mode."""

from ..harness import routine
from .. import symbols as S
from .drawing import AnimateTyres
from .sound import FlushSoundBuffers
from .text import PrintToken


@routine()
def MoveHorizon(g):
    """Move the point down the screen at which the palette changes from sky
    to track, to follow the horizon as the track pitches: screenTimer1 =
    &04D8 + (60 - horizonLine) * 64, with the offset kept to -11 .. +18 lines."""
    m = g.m
    g.c = 1
    a = g.sbc(60, m[S.horizonLine])
    if g.n:
        g.cmp(a, 0xF5)
        if not g.c:
            a = g.nz(0xF5)
            g.c = 1
    else:                                   # hori1 (the extra tracks make 18 22)
        g.cmp(a, g.code(S.hori1 + 1))
        if g.c:
            a = g.nz(g.code(S.hori1 + 5))
            g.c = 0
    saved = g.php()                         # C = the sign of the offset
    m[S.U] = a
    m[S.U] = g.ror(m[S.U])                  # (U A) = offset * 64, signed
    a = g.ror(0)
    g.plp(saved)
    m[S.U] = g.ror(m[S.U])
    a = g.ror(a)
    g.c = 0
    m[S.screenTimer1] = g.adc(a, 0xD8)
    g.a = m[S.screenTimer1 + 1] = g.adc(0x04, m[S.U])


@routine()
def SetScreenMode7(g):
    """Switch to mode 7 for the menus (printing token 46, which changes
    mode with VDU codes), and print with OSWRCH from now on."""
    m = g.m
    g.a = m[S.printMode] = g.nz(128)
    g.x = g.nz(46)
    g.jsr(PrintToken)


@routine()
def KillCustomScreen(g):
    """Switch off the custom screen: put back the MOS interrupt handler,
    stop the User VIA timer 1 interrupts, flush the sound buffers, and
    change to mode 7 (falls into SetScreenMode7)."""
    m = g.m
    # SEI ... CLI: a Python routine runs in one go, so nothing can interrupt it
    g.a = m[S.IRQ1V] = g.nz(m[S.irq1Address])
    g.a = m[S.IRQ1V + 1] = g.nz(m[S.irq1Address + 1])
    g.a = g.nz(0b01000000)
    g.sheila_write(0x6E, g.a)               # User VIA IER: timer 1 off
    g.i = 0                                 # (CLI)
    g.jsr(FlushSoundBuffers)
    SetScreenMode7(g)


# Where SetCustomScreen starts the two VIA timers (STA &FE65 and STA &FE45,
# after the vsync wait at cust3). They are also wait points, so the Python
# starts each timer at the same cycle as the original: the User VIA timer 1
# chain that switches the palette down the screen keeps that phase.
_START_USER_T1 = S.cust3 + 0x1F
_START_SYS_T1 = S.cust3 + 0x29


def _check_sta(g, addr, reg):
    if (g.code(addr), g.code(addr + 1), g.code(addr + 2)) != (0x8D, reg, 0xFE):
        raise RuntimeError(f"SetCustomScreen: expected STA &FE{reg:02X} at &{addr:04X}")


@routine(waits=(S.cust3, _START_USER_T1, _START_SYS_T1))
def SetCustomScreen(g):
    """Switch to the custom screen mode: program the CRTC and the ULA,
    blank the palette (all black), then at the next vsync start the User VIA
    timer 1 interrupt chain that switches the palette down the screen
    (ScreenHandler, put on IRQ1V), and restart the MOS's 100 Hz timer."""
    m = g.m
    g.i = 1                                 # SEI
    g.x = g.nz(13)
    while True:                             # cust1: the CRTC registers
        g.sheila_write(0x00, g.x)
        g.a = g.nz(m[S.screenRegisters + g.x])
        g.sheila_write(0x01, g.a)
        g.x = g.dec(g.x)
        if g.n:
            break
    g.x = g.dec(g.x)
    m[S.screenSection] = g.x                # &FE
    g.i = 0                                 # CLI
    g.a = g.nz(154)                         # the ULA control register
    g.x = g.nz(0b11000100)
    g.osbyte()
    g.c = 0
    g.a = g.nz(0x07)
    while True:                             # cust2: every colour black
        g.sheila_write(0x21, g.a)
        g.a = g.adc(g.a, 0x10)
        if g.c:
            break
    g.i = 1                                 # SEI
    g.a = m[S.irq1Address] = g.nz(m[S.IRQ1V])
    g.a = m[S.irq1Address + 1] = g.nz(m[S.IRQ1V + 1])
    g.a = g.nz(2)
    while True:                             # cust3: wait for vsync
        yield S.cust3
        g.bit(g.a, g.sheila(0x4D))
        if not g.z:
            break
    g.a = g.nz(0b01000000)                  # User VIA timer 1 free-running
    g.sheila_write(0x6B, g.a)
    g.a = g.nz(g.a | g.sheila(0x4B))        # and System VIA timer 1 too
    g.sheila_write(0x4B, g.a)
    g.a = g.nz(0b11000000)                  # timer 1 interrupts on, both VIAs
    g.sheila_write(0x6E, g.a)
    g.sheila_write(0x4E, g.a)
    g.a = g.nz(0xD4)                        # User VIA timer 1 = &11D4: the
    g.sheila_write(0x64, g.a)               # first section, from vsync
    g.a = g.nz(0x11)
    _check_sta(g, _START_USER_T1, 0x65)
    yield _START_USER_T1
    g.sheila_write(0x65, g.a)
    g.a = g.nz(0x01)                        # System VIA timer 1 = &3D01
    g.sheila_write(0x46, g.a)
    g.a = g.nz(0x3D)
    _check_sta(g, _START_SYS_T1, 0x45)
    yield _START_SYS_T1
    g.sheila_write(0x45, g.a)
    g.a = g.nz(0x1E)                        # latches: &4E1E for both, a whole
    g.sheila_write(0x46, g.a)               # field (20 ms)
    g.sheila_write(0x66, g.a)
    g.a = g.nz(0x4E)
    g.sheila_write(0x47, g.a)
    g.sheila_write(0x67, g.a)
    g.a = m[S.IRQ1V + 1] = g.nz(S.ScreenHandler >> 8)
    g.a = m[S.IRQ1V] = g.nz(S.ScreenHandler & 0xFF)
    g.i = 0                                 # CLI


# ScreenHandler's timed writes. Each is a wait point, so the Python makes the
# write on the same cycle as the original (the renderer switches palette at
# the scanline the write's cycle falls on, and timer 2, started at
# _SH_TIMER2, is where the game's random numbers come from). The routine is
# timed (costed by path), as each loop's first pass costs less than the rest.
_SH_ULA_TOP = S.hand1 + 2                   # STA &FE20: mode 4 for the text
_SH_PALETTE0 = S.hand2 + 3                  # STA &FE21 in the hand2 loop
_SH_ULA_SKY = S.hand5 + 2                   # STA &FE20: mode 5 for the sky
_SH_SKY = S.hand6                           # STA &FE21 in the hand6 loop
_SH_PALETTE2 = S.hand8 + 3
_SH_PALETTE3 = S.hand10 + 3
_SH_PALETTE4 = S.hand12 + 3
_SH_TIMER2 = S.hand13 - 7                   # STA &FE69: start User VIA timer 2
_SH_LATCH = S.hand13                        # STX &FE67: the next section's time


def _check_store(g, addr, opcode, reg):
    if (g.code(addr), g.code(addr + 1), g.code(addr + 2)) != (opcode, reg, 0xFE):
        raise RuntimeError(f"ScreenHandler: expected a store to &FE{reg:02X} at &{addr:04X}")


_SH_STORES = ((_SH_ULA_TOP, 0x8D, 0x20), (_SH_PALETTE0, 0x8D, 0x21), (_SH_ULA_SKY, 0x8D, 0x20),
              (_SH_SKY, 0x8D, 0x21), (_SH_PALETTE2, 0x8D, 0x21), (_SH_PALETTE3, 0x8D, 0x21),
              (_SH_PALETTE4, 0x8D, 0x21), (_SH_TIMER2, 0x8D, 0x69), (_SH_LATCH, 0x8E, 0x67))


@routine(waits=tuple(a for a, _, _ in _SH_STORES), timed=True, interrupt=S.irq1Address)
def ScreenHandler(g):
    """The interrupt handler for the custom screen. On a User VIA timer 1
    interrupt it sets up the next section of the screen (screenSection 0:
    mode 4 and the text palette; 1: mode 5, all blue for the sky, and the
    horizon's timer; 2: the track palette; 3 and 4: the dashboard palette,
    then animate the tyres and restart timer 2) and latches the time to the
    next section into the timer. Any other interrupt goes on to the MOS's
    handler (JMP (irq1Address), at ScreenHandler-3).

    Entered by an interrupt (the MOS has saved A in &FC). The original
    ends with RTI, which the harness does when this returns."""
    m = g.m
    if g.replay is None and not getattr(ScreenHandler, "_checked", False):
        for addr, opcode, reg in _SH_STORES:
            _check_store(g, addr, opcode, reg)
        ScreenHandler._checked = True
    g.a = g.nz(g.sheila(0x6D))              # User VIA IFR
    g.a = g.nz(g.a & 0b01000000)            # timer 1?
    if g.z:
        # ScreenHandler-3: JMP (irq1Address)
        g.jump(m[S.irq1Address] | (m[S.irq1Address + 1] << 8), g.s)
    g.sheila_write(0x6D, g.a)               # clear the timer 1 interrupt
    g.a = g.nz(g.x)                         # TXA : PHA
    pushed = g.a        # (kept here: below S the stack is scratch, and the
                        # harness parks this routine there at each wait)
    # CLD: binary arithmetic from here (g.adc and g.sbc are binary; RTI puts
    # the interrupted code's D flag back)
    g.a = g.nz(m[S.screenSection])
    if g.z:
        label = "hand1"
    elif g.n:
        label = "hand4"
    else:
        g.cmp(g.a, 2)
        if not g.c:
            label = "hand5"
        elif g.z:
            label = "hand7"
        else:
            g.cmp(g.a, 3)
            label = "hand9" if g.z else "hand11"    # (BCS hand11: C is set)

    if label == "hand4":                    # screenSection negative
        g.cmp(g.a, 0xFF)
        if not g.z:
            label = "hand14"                # not -1: do nothing
        else:
            m[S.screenSection] = g.inc(m[S.screenSection])  # -1 -> 0
            label = "hand3"                 # (BEQ: always)

    if label == "hand1":                    # section 0: the text lines
        g.a = g.nz(0b10001000)              # mode 4
        yield _SH_ULA_TOP
        g.sheila_write(0x20, g.a)
        g.x = g.nz(15)
        while True:                         # hand2
            g.a = g.nz(m[S.paletteSection0 + g.x])
            yield _SH_PALETTE0
            g.sheila_write(0x21, g.a)
            g.x = g.dec(g.x)
            if g.n:
                break
        label = "hand3"

    if label == "hand3":
        g.a = g.nz(0xC4)                    # (X A) = &0FC4
        g.x = g.nz(0x0F)
        label = "hand13"                    # (BNE: X is not zero)

    if label == "hand5":                    # section 1: the sky
        g.a = g.nz(0b11000100)              # mode 5
        yield _SH_ULA_SKY
        g.sheila_write(0x20, g.a)
        g.c = 0
        g.a = g.nz(0x03)                    # &03, &13 ... &F3: all blue
        while True:                         # hand6
            yield _SH_SKY
            g.sheila_write(0x21, g.a)
            g.a = g.adc(g.a, 0x10)
            if g.c:
                break
        g.c = 1                             # screenTimer2 = &153C - screenTimer1
        g.a = m[S.screenTimer2] = g.sbc(0x3C, m[S.screenTimer1])
        g.a = m[S.screenTimer2 + 1] = g.sbc(0x15, m[S.screenTimer1 + 1])
        g.a = g.nz(m[S.screenTimer1])       # (X A) = screenTimer1
        g.x = g.nz(m[S.screenTimer1 + 1])
        label = "hand13" if g.c else "hand7"    # BCS hand13, else fall in

    if label == "hand7":                    # section 2: the track
        g.x = g.nz(15)
        while True:                         # hand8
            g.a = g.nz(m[S.paletteSection2 + g.x])
            yield _SH_PALETTE2
            g.sheila_write(0x21, g.a)
            g.x = g.dec(g.x)
            if g.n:
                break
        g.a = g.nz(m[S.screenTimer2])       # (X A) = screenTimer2
        g.x = g.nz(m[S.screenTimer2 + 1])
        label = "hand13" if not g.z else "hand9"    # BNE hand13, else fall in

    if label == "hand9":                    # section 3: the dashboard
        g.x = g.nz(3)
        while True:                         # hand10
            g.a = g.nz(m[S.paletteSection3 + g.x])
            yield _SH_PALETTE3
            g.sheila_write(0x21, g.a)
            g.x = g.dec(g.x)
            if g.n:
                break
        g.a = g.nz(0x00)                    # (X A) = &1E00
        g.x = g.nz(0x1E)
        label = "hand13"                    # (BNE: X is not zero)

    if label == "hand11":                   # section 4: the rest of the dashboard
        g.x = g.nz(3)
        while True:                         # hand12
            g.a = g.nz(m[S.paletteSection4 + g.x])
            yield _SH_PALETTE4
            g.sheila_write(0x21, g.a)
            g.x = g.dec(g.x)
            if g.n:
                break
        m[S.screenSection] = g.x            # -1
        g.jsr(AnimateTyres)
        g.a = g.nz(0xFF)                    # start timer 2 counting from &FFxx
        yield _SH_TIMER2
        g.sheila_write(0x69, g.a)
        g.a = g.nz(0x16)                    # (X A) = &0B16
        g.x = g.nz(0x0B)
        label = "hand13"

    if label == "hand13":
        yield _SH_LATCH
        g.sheila_write(0x67, g.x)           # timer 1 latches = (X A)
        g.sheila_write(0x66, g.a)
        m[S.screenSection] = g.inc(m[S.screenSection])

    # hand14
    g.a = g.nz(pushed)                      # PLA : TAX
    g.x = g.nz(g.a)
    g.a = m[0xFC]                           # LDA &FC (the A the MOS saved)
    g.nz(g.a)
    # RTI (done by the harness)

