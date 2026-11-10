"""Category: Keyboard."""

from ..harness import routine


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
