"""Category: Keyboard."""

from ..harness import routine
from .. import symbols as S


@routine()
def ScanKeyboard(g):
    """Scan the keyboard for a specific key press.

    Arguments:  X   the negative INKEY value of the key (&80 to &FF)
    Returns:    Z   set if the key is being pressed
    """
    g.a = 129                   # OSBYTE 129 with Y = &FF scans for key X
    g.y = 0xFF
    g.osbyte()
    g.cmp(g.x, 0xFF)            # X = &FF if pressed, so this sets Z


@routine()
def GetADCChannel(g):
    """Read joystick axis X (1 = x, 2 = y).

    Returns:    A   the distance from centre, 0 to 127
                X   0 = right or down, 1 = left or up
                C   clear if A < 10
    """
    g.a = 128                               # OSBYTE 128 reads ADC channel X into (Y X)
    g.osbyte()
    g.x = 1
    g.c = 0
    a = g.adc(g.y, 128)
    if g.n:
        a ^= 0xFF
        g.x = 0
    g.a = a
    g.cmp(a, 10)


@routine()
def ProcessDrivingKeys(g):
    """Read the steering, throttle, brake and gear change from the keyboard
    or (if configured) the joystick, and update steering(Hi Lo),
    throttleBrake(State), and the gear (printing it on the gear stick)."""
    from .maths import Absolute16Bit, Multiply8x8, Negate16Bit, Negate16Bit_plus2
    from .text import PrintGearNumber
    m = g.m
    g.a = g.nz(0)
    m[S.V] = m[S.T] = m[S.gearChangeKey] = 0
    step = None
    g.bit(g.a, m[S.configJoystick])
    if g.n:
        # Part 1: joystick steering, squared, a quarter as much without SPACE
        g.x = g.nz(0x9D)
        ScanKeyboard(g)
        saved = g.php()
        g.x = g.nz(1)
        GetADCChannel(g)
        m[S.U] = g.a
        Multiply8x8(g)
        g.plp(saved)
        a = g.a
        if not g.z:
            a = g.lsr(a)
            m[S.T] = g.ror(m[S.T])
            a = g.lsr(a)
            m[S.T] = g.ror(m[S.T])
        pushed = a
        m[S.T] = g.nz(m[S.T] & 0xFE)
        m[S.T] = g.nz(g.nz(g.x) | m[S.T])   # bit 0 = the direction
        a = g.nz(pushed)
        step = "keys11"
    else:
        # Part 2: keyboard steering
        g.x = g.nz(0xA9)
        ScanKeyboard(g)
        if g.z:
            g.a = m[S.V] = g.nz(2)
        g.x = g.nz(0xA8)
        ScanKeyboard(g)
        if g.z:
            m[S.V] = g.inc(m[S.V])
        g.a = m[S.U] = g.nz(3)
        g.x = g.nz(0x9D)
        ScanKeyboard(g)
        if not g.z:
            g.a = g.nz(0)
            g.x = g.nz(2)
            g.cmp(2, m[S.steeringHi])
            if g.c:
                g.a = g.nz(1)
            m[S.U] = g.a
            g.a = m[S.T] = g.nz(128)
        a = g.nz(m[S.V])
        if g.z:                             # keys7: centre the wheel
            m[S.T] = g.nz(m[S.xTyreForceNoseLo] & 0xF0)
            g.a = g.nz(m[S.xTyreForceNoseHi])
            Absolute16Bit(g)
            a = g.lsr(g.a)
            m[S.T] = g.ror(m[S.T])
            a = g.lsr(a)
            m[S.T] = g.ror(m[S.T])
            g.cmp(a, 12)
            if g.c:
                a = g.nz(12)
            m[S.U] = a
            step = "keys9"
        else:
            g.cmp(a, 3)
            if g.z:
                step = "keys13"             # both keys: leave the steering alone
            else:
                a = g.nz(g.nz(a ^ m[S.steeringLo]) & 1)
                if g.z:
                    step = "keys9"
                else:
                    Negate16Bit_plus2(g)
                    m[S.U] = g.a
                    step = "keys9"
        if step == "keys9":
            a = g.nz(m[S.steeringLo])
            g.c = 1
            m[S.T] = a = g.sbc(a, m[S.T])
            a = g.sbc(m[S.steeringHi], m[S.U])
            g.cmp(a, 200)
            if g.c:
                g.a = a
                Negate16Bit(g)
                m[S.U] = g.a
                m[S.T] = g.nz(m[S.T] ^ 1)
                a = g.nz(m[S.U])
            step = "keys11"
    if step == "keys11":
        g.cmp(a, 145)
        if g.c:
            a = g.nz(145)
        m[S.steeringHi] = a
        g.a = m[S.steeringLo] = g.nz(m[S.T])
    # Part 3 and 4 (keys13): throttle and brake
    g.a = g.nz(m[S.leaveTrackTimer])
    step = "keys19"
    if g.z:
        g.bit(g.a, m[S.configJoystick])
        if g.n:
            g.x = g.nz(2)
            GetADCChannel(g)
            if g.c:
                m[S.T] = g.a
                m[S.T] = g.lsr(m[S.T])
                a = g.adc(g.asl(g.a), m[S.T])   # 1.5 * the distance from centre
                big = g.c
                if not big:
                    g.cmp(a, 250)
                    big = g.c
                if big:
                    g.cmp(g.x, 0)
                    step = "keys18" if g.z else "keys16"
                else:
                    step = "keys20"
        else:
            g.x = g.nz(0xAE)
            ScanKeyboard(g)
            if g.z:
                g.x = g.nz(1)
                step = "keys16"
            else:
                g.x = g.nz(0xBE)
                ScanKeyboard(g)
                if g.z:
                    g.x = g.nz(0)
                    step = "keys18"
    if step == "keys16":
        a = g.nz(255)
    elif step == "keys18":
        a = g.nz(250)
    elif step == "keys19":                  # neither: let the revs drop back
        g.x = g.nz(0x80)
        a = g.lsr(g.lsr(g.nz(m[S.revCount])))
        g.c = 0
        a = g.adc(a, 5)
    m[S.throttleBrakeState] = g.x
    g.a = m[S.throttleBrake] = a
    # Parts 5 and 6: the gear change
    step = None
    g.bit(g.a, m[S.configJoystick])
    if g.n:
        g.x = g.nz(0)
        g.a = g.nz(128)
        g.osbyte()                          # the fire buttons
        g.a = g.nz(g.nz(g.x) & 1)
        if g.z:
            step = "keys22"
        else:
            g.y = g.dec(g.nz(m[S.throttleBrakeState]))
            if not g.z:
                step = "keys23"
            else:
                g.a = g.nz(m[S.throttleBrake])
                g.cmp(g.a, 200)
                step = "keys24" if g.c else "keys23"
    else:
        g.x = g.nz(0x9F)
        ScanKeyboard(g)
        if g.z:
            step = "keys23"
        else:
            g.x = g.nz(0xEF)
            ScanKeyboard(g)
            step = "keys24" if g.z else "keys22"
    if step == "keys22":
        g.a = g.nz(0)
        m[S.gearChange] = 0
        return
    g.a = g.nz(0xFF) if step == "keys23" else g.nz(1)
    m[S.gearChangeKey] = g.dec(m[S.gearChangeKey])
    g.x = g.nz(m[S.gearChange])
    if not g.z:
        return
    m[S.gearChange] = g.a
    g.c = 0
    a = g.adc(g.a, m[S.gearNumber])
    g.cmp(a, 0xFF)
    if g.z:
        a = g.nz(0)
    else:
        g.cmp(a, 7)
        if g.z:
            a = g.nz(6)
    g.a = m[S.gearNumber] = a
    PrintGearNumber(g)
