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
| Computer assisted steering (CAS) on / off | SHIFT+f6 / SHIFT+f3 | **C** (one key, on the track), or ⇧6 / ⇧3 |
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

In Hi-Res (F12) the title waits for a key, a click or the controller, and the menus take the mouse
and the arrow keys as well:

| Action | Keys | Mouse | Controller |
|---|---|---|---|
| Choose an option | 1 to 6, ↑ ↓ | click it | D-pad or left stick |
| Continue | SPACE or RETURN | click it again, or the yellow line at the bottom | Cross (A) or Options |
| Enter a driver's name | type it, then RETURN | | Cross (A) takes the name shown, such as Player 1 |
| Pits: choose a wing | ↑ ↓, or RETURN for the next | click it | D-pad up, down |
| Pits: set a wing | ← →, or type 0 to 40 | drag the slider, or − and + | D-pad left, right |
| Pits: drive | SPACE (or RETURN on the front wing) | click TO DRIVE | Cross (A) |
| See the tables again after a race | ← | click the line at the bottom left | Circle (B) |

The wings start at 20 and 20, then where you last had them. In Classic a controller chooses with the
D-pad and continues with Cross (A); in the pits the D-pad sets the number and Cross (A) enters it.

## The window

| Action | Mac keys |
|---|---|
| Hi-Res on / off (on any screen) | F12 |
| Show or hide the track map (on the track) | M |
| Self-driving tutorial (on the track): off, Novice, Competent, Pro, off | D |
| Back to the track menu | ⌘T |
| Full screen on / off | ⌘F (or the green button) |
| Quit | ⌘Q |

The **key strip** under the picture shows the SHIFT keys (pit stop, keyboard or joystick, CAS,
retire, pause or resume, restart), each with its Mac key and the BBC key it stands for, then
Show/Hide Map, Self-Drive, Change Track and the full screen switch. Clicking a button presses those keys. The toggles show what a click does
next. The last button is the Hi-Res switch (F12).

The window keeps its proportions when you resize it.

## Game controller (PS5 DualSense, Xbox and other SDL controllers)

A controller is presented to the game as the BBC's analogue joystick, so the steering feel is
the original's own joystick code. When a controller is connected the game switches to joystick
control on the track; ⇧1 (or the strip) goes back to the keyboard, and ⇧2 back to the joystick.

| Control | Does |
|---|---|
| Left stick left / right | Steer |
| R2 / L2 triggers | Throttle / brake |
| R1 / L1, or Circle / Square | Gear up / gear down |
| Cross (A) | The joystick's fire button, as on the BBC; continue in the menus |
| D-pad, or left stick | In the menus: choose, and set the wings |
| Triangle (Y) | Start the engine (T) |
| Options (Start) | SPACE |

The original changes up a gear on the fire button only at full throttle, and down otherwise;
R1 and L1 do that for you.

## Self-driving tutorial

On the track, **D** (or the strip's **Self-Drive** button) lets the game drive, to show you the
lap: where to brake, how fast each bend goes, where to accelerate. Press it again to change the
level (Novice, Competent, Pro), and once more after Pro to take the wheel back; the button shows
the level a press changes to. A label in the sky shows the level while it drives. Use it in
practice: it does not know about the other cars.

It drives as a player with a controller would: through the game's own joystick controls, never
by moving the car itself. **Pro** takes every bend at the car's grip and brakes as late as is
safe. **Competent** is a little more cautious. **Novice** drives as a novice does: too slow,
too early and too hard on the brakes for the sharp corners, but hardly slowing for the gentle
bends. It drives down the middle of the road with a margin, so even Pro is about 15 to 20%
slower than the game's own Professional lap times.

## Hi-Res view (F12)

**F12** (or the strip's last button) switches between the original BBC picture and Hi-Res on any
screen. The title, the menus and the pits have their own Hi-Res screens (see Menus). On the track
it is a graded sky, the road and kerbs, Formula 3 cars, signs, the start flag and
corner markers drawn at the window's resolution, the view from the driver's seat of a 1980s F3 car
with its rev counter, gear knob, turning steering wheel and a CAS lamp to the right of the rev
counter (lit while CAS is on), the cars behind you in the mirrors, and a
realistic engine sound in place of the BBC's. Everything is drawn from the game's own state, so
the cars, signs and track are exactly where the original puts them; with F12 off the game is the
original.
