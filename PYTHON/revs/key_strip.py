"""
The function key strip under the game screen, like the card strip that sat
above the BBC's red function keys. Each button names a key the original game
reads, with the Mac key that presses it and the BBC key it stands for, and
clicking it presses those keys for a few frames. The toggles (keyboard or
joystick, computer assisted steering, pause or resume, full screen) show what
a click does next. Two buttons are the window's own (not the game's): the
track map (M) and the self-driving tutorial (D), whose state main.py keeps in
WINDOW. The last button is the F12 switch between the BBC picture and the
Hi-Res view (revs/hires.py).

The look follows the Elite conversion's strip. Window furniture only: nothing
here is part of the game.
"""

from __future__ import annotations

import pygame

from . import symbols as S

SHIFT = 1                                   # positive INKEY numbers (see main.INKEY)
F0, F1, F2, F3, F6, F7, COPY, DELETE, RIGHT = 33, 114, 115, 116, 118, 23, 106, 90, 122


class Button:
    """One button: its Mac key and BBC key, its label, and the INKEY numbers
    a click presses (or, for a window button, the action main.py carries out).
    A toggle has two of each, for its off and on states."""

    def __init__(self, mac, bbc, label, keys, on_mac=None, on_bbc=None, on_label=None,
                 on_keys=None, state=None, enabled=True, needs_joystick=False, action=None):
        self.off = (mac, bbc, label, keys)
        self.on = (on_mac or mac, on_bbc or bbc, on_label or label, on_keys or keys)
        self.state = state                  # m -> bool (on), or None
        self.enabled = enabled
        self.needs_joystick = needs_joystick    # only with a controller connected
        self.action = action

    def now(self, m):
        return self.on if self.state and self.state(m) else self.off


# The window's own switches, set by main.py: the map shown, the self-driver's level
WINDOW = {"map": False, "auto": None, "hires": False}
AUTO_NEXT = {None: "Novice", "Novice": "Competent", "Competent": "Pro", "Pro": "Off"}


class SelfDriveButton(Button):
    """Self-Drive: shows the level a click (or D) changes to next."""

    def now(self, m):
        nxt = AUTO_NEXT[WINDOW["auto"]]
        return ("D", "", ["Self-Drive", nxt], set())


BUTTONS = [
    Button("⇧0", "f0", ["Pit", "Stop"], {SHIFT, F0}),
    # Toggles show what a click (or the key) does next
    Button("⇧2", "f2", ["Use", "Joystick"], {SHIFT, F2},
           on_mac="⇧1", on_bbc="f1", on_label=["Use", "Keyboard"], on_keys={SHIFT, F1},
           state=lambda m: m[S.configJoystick] & 0x80, needs_joystick=True),
    Button("C", "f6", ["CAS", "On"], {SHIFT, F6},
           on_mac="C", on_bbc="f3", on_label=["CAS", "Off"], on_keys={SHIFT, F3},
           state=lambda m: m[S.configAssist] & 0x80),
    Button("⇧7", "f7", ["Retire"], {SHIFT, F7}),
    Button("P", "⇧COPY", ["Pause"], {SHIFT, COPY},
           on_mac="P", on_bbc="DELETE", on_label=["Resume"], on_keys={DELETE},
           state=lambda m: m[S.configPause] & 0x80),
    Button("⇧→", "⇧→", ["Restart", "Game"], {SHIFT, RIGHT}),
    Button("M", "", ["Show", "Map"], set(), on_label=["Hide", "Map"],
           state=lambda m: WINDOW["map"], action="map"),
    SelfDriveButton("D", "", ["Self-Drive", "Novice"], set(), action="autodrive"),
    Button("⌘T", "", ["Change", "Track"], set(), action="tracks"),
    Button("⌘F", "", ["Full", "Screen"], set(), on_label=["Exit Full", "Screen"],
           state=lambda m: pygame.display.is_fullscreen(), action="fullscreen"),
    Button("F12", "", ["Hi-Res", "View"], set(), on_label=["BBC", "View"],
           state=lambda m: WINDOW["hires"], action="hires"),
]

CAS_BUTTON = 2                              # the C key acts as this button
PAUSE_BUTTON = 4                            # the P key acts as this button

W, H = 960, 64                              # drawn at this size, then scaled with the window
CLICK_FRAMES = 5                            # how long a click holds the keys down


SYMBOLS = "⇧⌫→⌘"                             # drawn in the Mac's menu font, which has them


def _font(size: int, bold: bool, names=("menlo", "monaco", "sfnsmono", "dejavusansmono")):
    for name in names:
        path = pygame.font.match_font(name, bold=bold)
        if path:
            return pygame.font.Font(path, size)
    return pygame.font.Font(None, size + 4)


class KeyStrip:
    def __init__(self) -> None:
        self.key_font = _font(12, True)
        self.label_font = _font(11, False)
        self.symbol_font = _font(14, True, ("lucidagrande", "applesymbols", "dejavusans"))
        self.hover: int | None = None
        self._drawn: tuple | None = None
        self._surf = pygame.Surface((W, H))
        self._scaled: tuple | None = None
        self.joystick = False               # a controller is connected (set by main.py)
        self.loader = False                 # in the Revs+ loader: only Full Screen works
        self.held: set[int] = set()         # INKEY numbers pressed by a click
        self._held_frames = 0

    def button_at(self, x: float) -> int | None:
        """The button under x (0 to W), or None."""
        i = int(x * len(BUTTONS) // W)
        return i if 0 <= i < len(BUTTONS) else None

    def click(self, i: int, m) -> str | None:
        """Press button i: hold its keys down, or return its window action."""
        b = BUTTONS[i]
        if not self._enabled(b):
            return None
        if b.action:
            return b.action
        self.held = set(b.now(m)[3])
        self._held_frames = CLICK_FRAMES
        return None

    def tick(self) -> set[int]:
        """The INKEY numbers a click is holding down this frame."""
        if self._held_frames:
            self._held_frames -= 1
            if not self._held_frames:
                self.held = set()
        return self.held

    def surface(self, m, size: tuple[int, int]) -> pygame.Surface:
        """The strip drawn for the game's current state, scaled to size."""
        state = (self.hover, tuple(self._shown(b, m) for b in BUTTONS), frozenset(self.held),
                 tuple(self._enabled(b) for b in BUTTONS))
        if state != self._drawn:
            self._draw(*state)
            self._drawn = state
            self._scaled = None
        if self._scaled is None or self._scaled[0] != size:
            self._scaled = (size, pygame.transform.smoothscale(self._surf, size))
        return self._scaled[1]

    @staticmethod
    def _shown(b: Button, m) -> tuple:
        """What the button shows now: (on, mac, bbc, label lines, keys)."""
        mac, bbc, lines, keys = b.now(m)
        on = b.now(m) is b.on or (isinstance(b, SelfDriveButton) and WINDOW["auto"] is not None)
        return (on, mac, bbc, tuple(lines), frozenset(keys))

    def _enabled(self, button: Button) -> bool:
        if self.loader:                     # no game is running yet to take the keys
            return button.action == "fullscreen"
        return button.enabled and (self.joystick or not button.needs_joystick)

    def _draw(self, hover, on_states, held, enabled) -> None:
        s = self._surf
        s.fill((16, 17, 22))
        pygame.draw.line(s, (70, 75, 95), (0, 0), (W, 0), 1)
        bw = W / len(BUTTONS)
        for i, (button, shown) in enumerate(zip(BUTTONS, on_states)):
            on, mac, bbc, lines, keys = shown
            x0 = int(i * bw)
            r = pygame.Rect(x0 + 1, 3, int((i + 1) * bw) - x0 - 2, H - 6)
            lit = held and held == keys
            if not enabled[i]:
                bg, border = (18, 19, 24), (36, 38, 48)
            elif lit:
                bg, border = (34, 38, 52), (235, 195, 65)
            elif i == hover:
                bg, border = (28, 30, 42), (130, 140, 170)
            else:
                bg, border = (21, 22, 29), (46, 49, 62)
            pygame.draw.rect(s, bg, r, border_radius=3)
            pygame.draw.rect(s, border, r, width=1, border_radius=3)

            dim = not enabled[i]
            k = self._text(mac, self.key_font, (95, 60, 60) if dim else (175, 80, 80))
            s.blit(k, (r.x + 5, r.y + 3))
            if bbc:
                b = self._text(bbc, self.label_font, (110, 130, 170))
                s.blit(b, (r.right - 5 - b.get_width(), r.y + 4))

            if dim:
                col = (90, 92, 105)
            elif lit:
                col = (255, 235, 120)
            elif on:
                col = (120, 220, 255)       # a toggle in its second state
            else:
                col = (255, 255, 255) if i == hover else (220, 220, 230)
            surfs = [self.label_font.render(t, True, col) for t in lines]
            y = r.y + 20 + ((r.height - 20) - 13 * len(surfs)) // 2
            for j, t in enumerate(surfs):
                s.blit(t, (r.x + (r.width - t.get_width()) // 2, y + 13 * j))

    def _text(self, text: str, font: pygame.font.Font, col) -> pygame.Surface:
        """Text with any key symbols in it drawn in the symbol font."""
        parts = [(self.symbol_font if c in SYMBOLS else font).render(c, True, col) for c in text]
        h = max(p.get_height() for p in parts)
        out = pygame.Surface((sum(p.get_width() for p in parts), h), pygame.SRCALPHA)
        x = 0
        for c, p in zip(text, parts):
            out.blit(p, (x, (h - p.get_height()) // 2 + (0 if c in SYMBOLS else 1)))
            x += p.get_width()
        return out
