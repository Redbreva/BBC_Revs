"""Category: Screen mode."""

from ..harness import routine
from .. import symbols as S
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
    else:
        g.cmp(a, 18)
        if g.c:
            a = g.nz(18)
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
