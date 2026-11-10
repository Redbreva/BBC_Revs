"""Category: Sound."""

from ..harness import routine
from ..symbols import envelopeData, soundBuffer, soundData, volumeLevel, xStoreSound



def _add_offset(g, a: int, offset: int) -> int:
    """CLC : ADC #offset, leaving C and V as the 6502 does."""
    total = a + offset
    g.c = total >> 8
    g.v = 1 if (~(a ^ offset) & (a ^ total) & 0x80) else 0
    return total & 0xFF


@routine("MakeSound", offset=-3)
def MakeSound_minus3(g):
    """Make sound A at the current volume level."""
    g.y = g.m[volumeLevel]
    MakeSound(g)


@routine()
def MakeSound(g):
    """Make a sound.

    Arguments:  A   the sound number from the soundData table (0 to 4)
                Y   the volume level, or the envelope number (sound #3)
    Returns:    X   preserved
    """
    m = g.m
    m[xStoreSound] = g.x
    index = _add_offset(g, (g.a << 3) & 0xFF, soundData & 0xFF)
    block = (soundData & 0xFF00) + index    # this sound's OSWORD block
    m[block + 2] = g.y                      # low byte of amplitude/envelope
    channel = m[block] & 3
    m[soundBuffer + channel] = 7            # mark the channel's buffer as in use
    g.a = 7                                 # OSWORD 7 = SOUND
    g.x = block & 0xFF
    MakeSoundEnvelope(g)


@routine()
def DefineEnvelope(g):
    """Define sound envelope A (0 = the only envelope). X is preserved."""
    g.m[xStoreSound] = g.x
    g.x = _add_offset(g, g.a, envelopeData & 0xFF)
    g.a = 8                                 # OSWORD 8 = ENVELOPE
    MakeSoundEnvelope(g)


@routine()
def MakeSoundEnvelope(g):
    """Call OSWORD A (7 = make a sound, 8 = define an envelope) on the block
    at X in the soundData page, then restore X from xStoreSound."""
    g.y = soundData >> 8
    g.osword()
    g.nz(g.m[xStoreSound])
    g.x = g.m[xStoreSound]


@routine()
def FlushSoundBuffer(g):
    """Flush sound channel X's buffer (0 to 3), if it has anything in it.
    A and X are preserved."""
    m = g.m
    a = g.a
    if m[soundBuffer + g.x]:
        m[soundBuffer + g.x] = 0
        g.x |= 4                            # channels 0-3 are MOS buffers 4-7
        g.a = 21                            # OSBYTE 21 = flush buffer X
        g.osbyte()
        g.x &= 0xFB
    g.a = g.nz(a)                           # the final PLA sets N and Z


@routine()
def FlushSoundBuffers(g):
    """Flush all four sound channel buffers."""
    for x in (3, 2, 1, 0):
        g.x = x
        FlushSoundBuffer(g)
    g.x = g.nz(0xFF)                        # the loop counter ends at -1
