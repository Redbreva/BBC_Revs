# Acornsoft REVS: controls

The game reads the BBC Micro's keys exactly as the 1985 original did. Every original key works
in the window; the Mac alternatives below are added on top.

## Driving

| Action | BBC key | Mac alternative |
|---|---|---|
| Throttle | S | ↑ |
| Brake | A | ↓ |
| Steer left | L | ← |
| Steer right | ; | → |
| Steer faster (hold while steering) | SPACE | |
| Gear up | Q | |
| Gear down | TAB | |
| Start the engine | T | |

## Pit stop, pause and the other SHIFT keys

The original reads its function keys only with SHIFT held. In the window, SHIFT and a digit
stands for SHIFT and that function key, so no fn key is needed. The Mac's F1 to F10 keys
(F10 for f0) work too.

| Action | BBC keys | Mac keys |
|---|---|---|
| Pause / resume | SHIFT+COPY / DELETE | **P** (one key, on the track), or ⇧End / ⌫ |
| Pit stop | SHIFT+f0 | ⇧0 |
| Keyboard control | SHIFT+f1 | ⇧1 |
| Joystick control | SHIFT+f2 | ⇧2 |
| Volume down / up | SHIFT+f4 / SHIFT+f5 | ⇧4 / ⇧5 (or the Mac's own volume keys) |
| Computer assisted steering (CAS) on / off | SHIFT+f6 / SHIFT+f3 | ⇧6 / ⇧3 |
| Retire from the race | SHIFT+f7 | ⇧7 |
| Restart the game | SHIFT+→ | ⇧→ (or ⇧PgDn) |

## Computer assisted steering (CAS)

CAS comes from the Superior Software release and Revs+. While you are steering, it adds steering
of its own towards the edge of the track ahead on the side you are steering to, to help you
round the bends: more at low speed and on tighter corners. It does nothing while you are not
steering, or while the car faces backwards. A small mark under the 12 on the rev counter
shows it is on. It starts off, as in Revs+.

## Menus

The game starts with the Revs+ loading screen (any key skips it) and track menu: press 1 to 6
for Brands Hatch, Donington Park, the Nürburgring, Oulton Park, Silverstone or Snetterton, then
SPACE or RETURN. ⌘T (or the strip's Change Track) comes back to it from the game.

| Action | Keys |
|---|---|
| Choose an option | 1, 2, 3 (or the numeric keypad) |
| Continue | SPACE, or RETURN |
| Type a name or number | letters and digits; RETURN ends it, DELETE (⌫) rubs out |

## The window

| Action | Mac keys |
|---|---|
| Show or hide the track map (on the track) | M |
| Back to the track menu | ⌘T |
| Full screen on / off | ⌘F (or the green button) |
| Quit | ⌘Q |

The **key strip** under the picture shows the SHIFT keys (pit stop, keyboard or joystick, CAS,
retire, pause or resume, restart), each with its Mac key and the BBC key it stands for, then
Change Track and the full screen switch. Clicking a button presses those keys. The toggles show what a click does
next. The last button is kept for the Hi-Res switch (F12), still to come.

The window keeps its proportions when you resize it.

## Game controller (PS5 DualSense, Xbox and other SDL controllers)

A controller is presented to the game as the BBC's analogue joystick, so the steering feel is
the original's own joystick code. When a controller is connected the game switches to joystick
control on the track; ⇧1 (or the strip) goes back to the keyboard, and ⇧2 back to the joystick.

| Control | Does |
|---|---|
| Left stick left / right | Steer |
| R2 / L2 triggers | Throttle / brake |
| R1 / L1 | Gear up / gear down |
| Cross (A) | The joystick's fire button, as on the BBC; continue in the menus |
| Triangle (Y) | Start the engine (T) |
| Options (Start) | SPACE |

The original changes up a gear on the fire button only at full throttle, and down otherwise;
R1 and L1 do that for you.
