"""Category: Keyboard."""

from ..harness import routine
from .. import extras, symbols as S
from .drivers import GetDriverAddress
from .screen_buffer import ResetTrackLines
from .sound import DefineEnvelope, FlushSoundBuffers
from .text import GetNumberFromText, PrintHeader, PrintToken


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
    if extras.CAS:
        step, a = _steering_cas(g)
    else:
        step, a = _steering(g)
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


def _steering(g):
    """ProcessDrivingKeys parts 1 and 2, as in the Acornsoft release: returns
    where it goes on (keys11 with A, or keys13)."""
    from .maths import Absolute16Bit, Multiply8x8, Negate16Bit, Negate16Bit_plus2
    m = g.m
    step, a = None, None
    g.bit(g.a, m[S.configJoystick])
    if g.n:
        # Part 1: joystick steering, squared, a quarter as much without SPACE
        g.x = g.nz(0x9D)
        ScanKeyboard(g)
        saved = g.php()
        g.x = g.nz(1)
        GetADCChannel(g)
        m[S.U] = g.a
        g.jsr_site(S.ProcessDrivingKeys + 26, Multiply8x8)    # (HookJoystick)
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
    return step, a


# -- Computer assisted steering (CAS), from the Revs+ / Superior release ------
# Used instead of _steering when extras.CAS is on. The Revs+ code scans SPACE
# before choosing joystick or keyboard, limits the wheel's self-centring to how
# far it is turned (SetSteeringLimit), and passes the steering through
# AssistSteering (joystick) or AssistSteeringKeys (keyboard). Those are reached
# by JMP from ProcessDrivingKeys and JMP back into it, so they are part of it
# here. Proved against the Revs+ original by tools/verify_cas.py.

def _steering_cas(g):
    """ProcessDrivingKeys parts 1 and 2, as in Revs+: returns where it goes
    on (keys11 with A, or keys13)."""
    from .maths import Absolute16Bit, Multiply8x8, Negate16Bit, Negate16Bit_plus2
    m = g.m
    g.x = g.nz(0x9D)                        # SPACE, scanned first (PHP)
    ScanKeyboard(g)
    space = g.php()
    g.bit(g.a, m[S.configJoystick])
    if g.n:
        # Part 1: joystick steering, squared, a quarter as much without SPACE
        g.x = g.nz(1)
        GetADCChannel(g)
        m[S.U] = g.a
        g.jsr_site(S.ProcessDrivingKeys + 26, Multiply8x8)    # (HookJoystick)
        g.plp(space)
        a = g.a
        if not g.z:
            a = g.lsr(a)
            m[S.T] = g.ror(m[S.T])
            a = g.lsr(a)
            m[S.T] = g.ror(m[S.T])
        m[S.U] = a                          # keys1: STA U
        m[S.T] = g.nz(m[S.T] & 0xFE)
        m[S.T] = g.nz(g.nz(g.x) | m[S.T])   # bit 0 = the direction
        g.a = g.nz(m[S.U])
        label = _assist_steering(g)         # JMP AssistSteering
        if label == "keys11":
            return "keys11", g.a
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
        g.plp(space)                        # PLP: was SPACE pressed?
        if not g.z:
            g.a = g.nz(0)
            g.x = g.nz(2)
            g.cmp(2, m[S.steeringHi])
            if g.c:
                g.a = g.nz(1)
            m[S.U] = g.a
            g.a = m[S.T] = g.nz(128)
        a = g.nz(m[S.V])                    # keys6
        if g.z:
            label = "keys7"
        else:
            g.cmp(a, 3)
            if g.z:
                return "keys13", None       # both keys: leave the steering alone
            a = g.nz(g.nz(a ^ m[S.steeringLo]) & 1)
            if g.z:
                label = "keys9"
            else:
                Negate16Bit_plus2(g)
                m[S.U] = g.a                # keys8
                label = "keys9"
    if label == "keys7":                    # centre the wheel
        m[S.T] = g.nz(m[S.xTyreForceNoseLo] & 0xF0)
        g.a = g.nz(m[S.xTyreForceNoseHi])
        Absolute16Bit(g)
        a = g.lsr(g.a)
        m[S.T] = g.ror(m[S.T])
        a = g.lsr(a)
        m[S.T] = g.ror(m[S.T])
        g.cmp(a, m[S.steeringHi])           # no further than the wheel is turned
        g.a = a
        g.jsr(_set_steering_limit)
        m[S.U] = g.a                        # keys8
        label = "keys9"
    if label == "keys9":
        _assist_steering_keys(g)            # JMP AssistSteeringKeys (A = steeringLo)
    # keys10: steering(Hi Lo) - (U T)
    g.c = 1
    m[S.T] = a = g.sbc(g.a, m[S.T])
    a = g.sbc(m[S.steeringHi], m[S.U])
    g.cmp(a, 200)
    if g.c:
        g.a = a
        Negate16Bit(g)
        m[S.U] = g.a
        m[S.T] = g.nz(m[S.T] ^ 1)
        a = g.nz(m[S.U])
    return "keys11", a


def _get_steering_assist(g):
    """GetSteeringAssist: show or hide the CAS mark on the rev counter, and
    return X = configAssist (Z set if CAS is off), C = bit 7 of
    directionFacing (set if the car faces backwards), A preserved."""
    m = g.m
    pushed = g.a                            # PHA
    a = g.nz(m[S.configAssist])
    scr = g.scr                             # (the mark is in the picture)
    scr[S.assistRight1] = a
    a = scr[S.assistRight2] = g.lsr(a)
    a = scr[S.assistLeft2] = g.lsr(a)
    scr[S.assistLeft1] = g.lsr(a)
    g.rol(g.nz(m[S.directionFacing]))
    g.a = g.nz(pushed)                      # PLA
    g.x = g.nz(m[S.configAssist])


def _set_steering_limit(g):
    """SetSteeringLimit: after CMP steeringHi, if A >= steeringHi set
    (A T) = |steering(Hi Lo)|."""
    m = g.m
    if g.c:
        m[S.T] = g.nz(m[S.steeringLo] & 0xFE)
        g.a = g.nz(m[S.steeringHi])


def _assist_steering(g) -> str:
    """AssistSteering (the joystick): with A the joystick's steering, return
    where ProcessDrivingKeys goes on: keys11 (CAS off, or facing backwards:
    A kept), keys7 (the joystick is hardly steering) or keys10 (CAS applied,
    A = steeringLo)."""
    m = g.m
    g.jsr(_get_steering_assist)
    if g.z or g.c:
        return "keys11"                     # asst1
    g.cmp(g.a, 5)
    if not g.c:
        return "keys7"
    a = g.nz(m[S.T] ^ 1)                    # asst4: 3 for right, 2 for left
    g.lsr(a)
    g.a = g.sbc(g.nz(3), 0)
    _assist(g)
    return "keys10"


def _assist_steering_keys(g):
    """AssistSteeringKeys (the keyboard): apply CAS while a steering key is
    held, and return A = steeringLo."""
    m = g.m
    g.jsr(_get_steering_assist)
    if not g.z and not g.c:
        g.a = g.nz(m[S.V])
        if not g.z:
            _assist(g)
            return
    g.a = g.nz(m[S.steeringLo])             # asst13


def _assist(g):
    """asst5 to asst13: with A = 2 when steering left, set (U T) to the
    assisted steering change, pulling towards the verge being steered for,
    harder at low speed and on tighter corners; return A = steeringLo."""
    from .maths import Absolute16Bit, Multiply8x16, Negate16Bit_plus2
    m = g.m
    g.x = g.nz(50)                          # left: the left verge's entry
    g.cmp(g.a, 2)
    if not g.z:
        g.x = g.nz(10)                      # right
    # (W V) = steering(Hi Lo) as a signed number, +256 right or -256 left
    a = m[S.V] = g.nz(m[S.steeringLo])
    g.lsr(a)
    a = g.nz(m[S.steeringHi])
    if g.c:
        g.nz(0)
        g.c = 1
        m[S.V] = g.sbc(0, m[S.V])
        a = g.sbc(0, m[S.steeringHi])
    g.c = 0                                 # asst7
    a = g.adc(a, 1)
    g.cmp(g.x, 50)
    if g.z:
        a = g.sbc(a, 2)
    m[S.W] = a                              # asst8
    # (A T) = X-th xVergeRight - (W V), and its size in (V T)
    g.c = 1
    m[S.T] = g.sbc(m[S.xVergeRightLo + g.x], m[S.V])
    g.a = g.sbc(m[S.xVergeRightHi + g.x], m[S.W])
    sign = g.php()
    g.jsr(Absolute16Bit)
    m[S.V] = g.a
    g.y = g.nz(m[S.playerSegmentIndex])
    # U = max(32 + 2 * max(0, 60 - playerSpeedHi), 16 * the corner's steering)
    g.c = 1
    a = g.sbc(60, m[S.playerSpeedHi])
    if g.n:
        a = g.nz(0)
    a = g.asl(a)                            # asst9
    a = g.adc(a, 32)
    m[S.U] = a
    a = g.nz(m[S.segmentSteering + g.y])
    a = g.nz(a & 0x7F)
    g.cmp(a, 64)
    if g.c:
        a = g.nz(2)
    g.cmp(a, 8)                             # asst10
    if g.c:
        a = g.nz(7)
    a = g.asl(g.asl(g.asl(g.asl(a))))       # asst11
    g.cmp(a, m[S.U])
    if g.c:
        m[S.U] = a
    g.jsr(Multiply8x16)                     # asst12: (U T) = U * (V T) / 256
    g.a = g.nz(m[S.U])
    g.plp(sign)
    g.jsr(Absolute16Bit)
    m[S.U] = g.a
    m[S.T] = g.nz(m[S.T] & 0xFE)
    g.lsr(g.nz(m[S.steeringLo]))
    if not g.c:
        g.jsr(Negate16Bit_plus2)
        m[S.U] = g.a
    g.a = g.nz(m[S.steeringLo])             # asst13


# The routines below wait, so they are generators: `yield W` marks where the
# original waits (see WAIT_POINTS in harness.py), and callers use `yield from`.

@routine()
def GetTextInput(g):
    """Read a line of up to X characters from the keyboard into the buffer
    at (Y A), echoing it and padding it with spaces to X characters; SPACE
    is ignored at the start of the line. Waits for each key."""
    m = g.m
    m[S.P] = g.a
    m[S.Q] = g.y
    m[S.W] = g.x
    g.a = g.nz(2)                           # input from the keyboard
    g.x = g.nz(0)
    g.osbyte()
    g.a = g.nz(21)                          # flush the keyboard buffer
    g.x = g.nz(0)
    g.osbyte()
    g.y = g.nz(0)                           # text1
    while True:
        yield from g.osrdch()               # text2
        if g.c:                             # text7: ESCAPE: acknowledge it
            g.a = g.nz(g.y)
            saved = g.a                     # (PHA)
            g.a = g.nz(126)
            g.osbyte()
            g.a = g.nz(saved)               # (PLA)
            g.y = g.nz(g.a)
            continue
        g.cmp(g.a, 13)
        if g.z:
            break                           # RETURN
        g.cmp(g.a, ord(" "))
        if not g.c:
            continue                        # control characters are ignored
        if g.z:                             # SPACE
            g.cmp(g.y, 0)
            if g.z:
                continue
        g.cmp(g.a, 127)                     # text3
        if g.c:
            if not g.z:
                continue
            g.y = g.dec(g.y)                # DELETE
            if g.n:
                g.y = g.nz(0)               # (BMI text1)
                continue
        else:
            g.cmp(g.y, m[S.W])              # text4
            if g.z:
                g.a = g.nz(7)               # the buffer is full: beep
            else:
                m[((m[S.P] | (m[S.Q] << 8)) + g.y) & 0xFFFF] = g.a     # text5
                g.y = g.inc(g.y)
        g.oswrch()                          # text6
    while True:                             # text9: pad with spaces
        g.cmp(g.y, m[S.W])
        if g.z:
            return
        g.a = g.nz(ord(" "))                # text10
        m[((m[S.P] | (m[S.Q] << 8)) + g.y) & 0xFFFF] = g.a
        g.y = g.inc(g.y)                    # text8


@routine()
def GetNumberInput(g):
    """Read a number of up to two digits from the keyboard into T, asking
    again (deleting what was typed) until it is a valid number."""
    while True:
        g.a = g.nz(S.T & 0xFF)
        g.y = g.nz(S.T >> 8)
        g.x = g.nz(2)
        yield from GetTextInput(g)
        g.jsr(GetNumberFromText)
        if not g.c:
            return                          # numb2
        while True:                         # numb1: delete what was typed
            g.y = g.dec(g.y)
            if g.n:
                break                       # (BMI GetNumberInput)
            g.a = g.nz(127)
            g.oswrch()


@routine()
def GetDriverName(g):
    """Read the current player's name (12 characters) from the keyboard."""
    g.x = g.nz(g.m[S.currentPlayer])
    g.jsr(GetDriverAddress)
    g.x = g.nz(12)
    yield from GetTextInput(g)


@routine(waits=(S.shif4,))
def ProcessShiftedKeys(g):
    """Check the shifted configuration keys (Y is the number of keys to
    check, less one) and act on them: pause the game (waiting, with the
    track lines reset, until the unpause key), and change the volume."""
    m = g.m
    m[S.T] = g.y
    g.x = g.nz(0xFF)
    g.jsr(ScanKeyboard)                     # SHIFT
    if not g.z:
        return                              # shif10
    g.y = g.nz(m[S.T])
    while True:                             # shif1
        m[S.T] = g.y
        g.x = g.nz(m[S.shiftedKeys + g.y])
        g.jsr(ScanKeyboard)
        if g.z:                             # shif2: this key is pressed
            g.y = g.nz(m[S.T])
            g.a = g.nz(m[S.configKeys + g.y] & 0x0F)
            g.x = g.nz(g.a)
            g.a = g.nz(m[S.configKeys + g.y] & 0xF0)
            m[S.configStop + g.x] = g.a
            break
        g.y = g.nz(m[S.T])
        g.y = g.dec(g.y)
        if g.n:
            break                           # (BMI shif3)
    g.a = g.nz(m[S.configPause])            # shif3
    if not g.z:
        if g.n:                             # pause
            g.jsr(FlushSoundBuffers)
            while True:
                yield S.shif4
                g.jsr(ResetTrackLines)
                g.x = g.nz(0xA6)
                g.jsr(ScanKeyboard)
                if g.z:
                    break
        m[S.soundRevCount] = g.inc(m[S.soundRevCount])  # shif5
        g.a = m[S.configPause] = g.nz(0)
    g.y = g.nz(m[S.volumeLevel])            # shif6
    g.a = g.nz(m[S.mainLoopCounterLo] & 1)
    if g.z:
        g.a = g.nz(m[S.configVolume])
        if g.z:
            return                          # shif10
        change = True
        if not g.n:                         # shif7: quieter
            g.y = g.dec(g.y)
            g.cmp(g.y, 241)
            change = g.c
        else:                               # louder
            g.y = g.inc(g.y)
            if not g.z and not g.n:
                change = False              # (BPL shif9)
        if change:                          # shif8
            m[S.volumeLevel] = g.y
            g.a = g.nz(g.y)
            g.a = g.nz(g.a ^ 0xFF)
            g.c = 0
            g.a = g.adc(g.a, 1)
            g.a = m[S.envelopeData + 12] = g.asl(g.asl(g.asl(g.a)))
            g.a = g.nz(0)
            g.jsr(DefineEnvelope)
            m[S.soundRevCount] = g.inc(m[S.soundRevCount])
    g.a = m[S.configVolume] = g.nz(0)       # shif9


@routine()
def CheckRestartKeys(g):
    """If SHIFT and right arrow are pressed (and were not already held),
    restart the game from the main menu (RestartGame, which never returns);
    otherwise return."""
    m = g.m
    g.x = g.nz(0xFF)                        # SHIFT
    g.jsr(ScanKeyboard)
    if g.z:
        g.x = g.nz(0x86)                    # right arrow
        g.jsr(ScanKeyboard)
        if g.z:
            g.bit(g.a, m[S.pressingShiftArrow])
            if g.n:
                return                      # rest2: still held from last time
            RestartGame(g)
    m[S.pressingShiftArrow] = g.lsr(m[S.pressingShiftArrow])   # rest1


@routine()
def RestartGame(g):
    """Restart the game: reset the stack to where the game started it and
    jump to MainLoop (never returns)."""
    m = g.m
    g.x = g.nz(m[S.startingStack])
    s = g.x                                 # TXS
    m[S.pressingShiftArrow] = g.ror(m[S.pressingShiftArrow])
    g.jump(S.MainLoop, s)


@routine()
def WaitForSpace(g):
    """Print a prompt and wait for SPACE (falls into WaitForSpaceReturn
    with A = 0)."""
    g.a = g.nz(0)
    yield from WaitForSpaceReturn(g)


@routine(waits=(S.wait1, S.wait2))
def WaitForSpaceReturn(g):
    """Print a prompt and wait for SPACE to be released and pressed, or, if
    bit 7 of A is set, for RETURN too (clearing bit 7 of G if it was RETURN).
    Checks the restart keys while it waits."""
    m = g.m
    m[S.G] = g.a
    g.x = g.nz(30)
    g.jsr(PrintToken)
    as_space = extras.RETURN_AS_SPACE and not m[S.G] & 0x80
    while True:                             # wait1: until SPACE is released
        yield S.wait1
        g.x = g.nz(0x9D)
        g.jsr(ScanKeyboard)
        if not g.z:
            if as_space:                    # (and RETURN, when it acts as SPACE)
                g.x = g.nz(0xB6)
                g.jsr(ScanKeyboard)
                if g.z:
                    continue
            break
    while True:                             # wait2
        yield S.wait2
        g.x = g.nz(0x9D)                    # SPACE
        g.jsr(ScanKeyboard)
        if g.z:
            return                          # wait3
        if as_space:
            g.x = g.nz(0xB6)                # RETURN, acting as SPACE
            g.jsr(ScanKeyboard)
            if g.z:
                return
        g.jsr(CheckRestartKeys)
        g.bit(g.a, m[S.G])
        if not g.n:
            continue
        g.x = g.nz(0xB6)                    # RETURN
        g.jsr(ScanKeyboard)
        if g.z:
            m[S.G] = g.lsr(m[S.G])
            return


@routine(waits=(S.mopt1,))
def GetMenuOption(g):
    """Wait for a menu choice from keys 1 to X (highlighting it) and then
    SPACE; return the choice, less one, in X. Checks the restart keys while
    it waits."""
    m = g.m
    g.y = g.nz(0)
    m[S.W] = g.y
    m[S.U] = g.x
    while True:
        yield S.mopt1                       # mopt1
        g.jsr(CheckRestartKeys)
        g.y = g.nz(m[S.U])
        pressed = False
        while True:                         # mopt2: keys U down to 0 (SPACE)
            m[S.V] = g.y
            g.x = g.nz(m[extras.menu_keys() + g.y])   # (menuKeysSup with CAS)
            g.jsr(ScanKeyboard)
            if not g.z and m[S.V] == 0 and extras.RETURN_AS_SPACE:
                g.x = g.nz(0xB6)                # RETURN, acting as SPACE
                g.jsr(ScanKeyboard)
            if g.z:
                pressed = True
                break
            g.y = g.nz(m[S.V])
            g.y = g.dec(g.y)
            if g.n:
                break
        if not pressed:
            continue
        g.y = g.nz(m[S.V])                  # mopt3
        if g.z:                             # SPACE
            g.a = g.nz(m[S.W])
            if g.z:
                continue                    # no choice made yet
            g.a = g.scr[S.row24_column5] = g.nz(152)
            g.x = g.nz(m[S.G])
            g.x = g.dec(g.x)
            return
        m[S.G] = g.y                        # mopt4: a number key
        g.a = g.nz(m[S.W])
        if g.z:
            g.x = g.nz(30)
            m[S.W] = g.x
            g.jsr(PrintToken)
        g.x = g.nz(0)                       # mopt5: highlight the choice
        g.y = g.nz(1)
        while True:                         # mopt6
            g.a = g.nz(132)
            g.cmp(g.y, m[S.G])
            if g.z:
                g.a = g.nz(129)
            g.scr[S.row18_column5 + g.x] = g.a  # mopt7
            g.a = g.nz(g.x)
            g.c = 0
            g.a = g.adc(g.a, 80)
            g.x = g.nz(g.a)
            g.y = g.inc(g.y)
            g.cmp(g.y, m[S.U])
            if g.c and not g.z:
                break


@routine()
def GetWingSettings(g):
    """Ask for the rear and front wing settings, then wait for SPACE."""
    m = g.m
    g.x = g.nz(5)
    g.jsr(PrintHeader)
    g.x = g.nz(24)
    g.jsr(PrintToken)
    yield from GetNumberInput(g)
    m[S.rearWingSetting] = g.a
    g.x = g.nz(25)
    g.jsr(PrintToken)
    yield from GetNumberInput(g)
    m[S.frontWingSetting] = g.a
    yield from WaitForSpace(g)
