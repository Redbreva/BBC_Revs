# Acornsoft REVS: controls

The game reads the BBC Micro's keys exactly as the 1985 original did. Every original key works
in the window; the Mac alternatives below are added on top.

## Function keys

Laid out as in the other games of the series. Press the key, or click its button on the strip under
the picture. A button that is on is blue, and one that cannot be used now is dimmed.

| Key | Button | What it does |
|---|---|---|
| F1 | PLAY | Continues, on the title and in the menus; RESUME when paused; a blue PLAYING on the track |
| F2 | PAUSE | Pauses or carries on (also **P**) |
| F3 | SOUND | Sound on / off |
| F4 | PIT STOP | Back to the pits, once the car has stopped |
| F5 | LINE | Practice-only Optimal Racing Line: OFF / CONS / OPT (Hi-Res only; also **C** or **R**) |
| F6 | MAP | Track map on / off (also **M**) |
| F7 | DEMO | Watch or stop the verified Hi-Res Track Demo with live commentary |
| F8 | CONTROL | KEYS or JOYSTICK, on any screen while a controller is connected; remembered |
| F9 | RETIRE / END QUAL | Ends qualifying early straight to the race start (with your best lap kept); retires from a race (back to start in practice); in the menus, RESTART |
| F10 | FULLSCRN | Full screen on / off (also **⌘F**) |
| F11 | TRACKS | Back to the track menu (also **⌘T**) |
| F12 | HI-RES | Hi-Res on / off, on any screen |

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
stands for SHIFT and that function key. SHIFT with the Mac's own F1 to F7, and F10 for f0, works
too; without SHIFT they are the function keys above.

| Action | BBC keys | Mac keys |
|---|---|---|
| Pause / resume | SHIFT+COPY / DELETE | **F2** or **P** (one key, on the track), or ⇧End / ⌫ |
| Pit stop | SHIFT+f0 | **F4**, or ⇧0 |
| Keyboard control | SHIFT+f1 | **F8**, or ⇧1 |
| Joystick control | SHIFT+f2 | **F8**, or ⇧2 |
| Volume down / up | SHIFT+f4 / SHIFT+f5 | ⇧4 / ⇧5 (or the Mac's own volume keys) |
| Computer assisted steering (CAS) on / off | SHIFT+f6 / SHIFT+f3 | ⇧6 / ⇧3 (defaults ON for Keys, OFF for Controller) |
| Retire from the race | SHIFT+f7 | **F9**, or ⇧7 |
| Restart the game | SHIFT+→ | ⇧→ (or ⇧PgDn), **F9** in the menus, or **Game › Restart Game** |

## Computer assisted steering (CAS)

CAS comes from the Superior Software release and Revs+. While you are steering, it adds steering
of its own towards the edge of the track ahead on the side you are steering to, to help you
round the bends: more at low speed and on tighter corners. It does nothing while you are not
steering, or while the car faces backwards. A small mark under the 12 on the rev counter (the red
**CAS** lamp to the right of the rev counter in Hi-Res) shows it is on.

- **Keyboard (`KEYS`) — defaults ON:** Digital keys are strictly on/off with no analogue
  feathering, so holding a smooth line through corners without help is much harder; CAS smooths
  that out for keyboard driving.
- **Controller (`JOYSTICK`) — defaults OFF:** The analogue thumbstick and progressive steering
  curve give fine, continuous control from gentle straight-line trim to full lock, so leaving CAS
  off keeps turn-in direct and prevents the assist from fighting your chosen line.

Press **⇧6** (on) or **⇧3** (off) to override the default manually at any time during a session.

## Menus

The game starts with the Revs+ loading screen (any key skips it) and track menu: press 1 to 6
for Brands Hatch, Donington Park, the Nürburgring, Oulton Park, Silverstone or Snetterton, then
SPACE or RETURN. F11 (or ⌘T) comes back to it from the game.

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

Full screen is F10, ⌘F or the green button, and ⌘Q quits. The game remembers whether you last used
the BBC picture or Hi-Res (F12), and KEYS or JOYSTICK (F8).

The window keeps its proportions when you resize it.

## Game controller (PS5 DualSense, Xbox and other SDL controllers)

A controller is presented to the game as the BBC's analogue joystick, so the steering feel is
the original's own joystick code. The first time you connect one the game chooses JOYSTICK; F8 (or
CONTROL on the strip) changes between KEYS and JOYSTICK on any screen, from the title onwards, and
the choice is remembered. With KEYS the controller does nothing.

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

On the track, **F7** or **D** (or the strip's SELFDRIVE button) lets the game drive, to show you the
lap: where to brake, how fast each bend goes, where to accelerate. Press it again to change the
level (Novice, Competent, Pro), and once more after Pro to take the wheel back; the button shows
the level now. A label in the sky shows the level while it drives. Use it in
practice: it does not know about the other cars.

It drives as a player with a controller would: through the game's own joystick controls, never
by moving the car itself. **Pro** takes every bend at the car's grip and brakes as late as is
safe. **Competent** is a little more cautious. **Novice** drives as a novice does: too slow,
too early and too hard on the brakes for the sharp corners, but hardly slowing for the gentle
bends. It drives down the middle of the road with a margin, so even Pro is about 15 to 20%
slower than the game's own Professional lap times.

## Hi-Res view (F12)

**F12** switches between the original BBC picture and Hi-Res on any
screen. The title, the menus and the pits have their own Hi-Res screens (see Menus). On the track
it is a graded sky, the road and kerbs, Formula 3 cars, signs, the start flag and
corner markers drawn at the window's resolution, the view from the driver's seat of a 1980s F3 car
with its rev counter, gear knob, turning steering wheel and a CAS lamp to the right of the rev
counter (lit while CAS is on), the cars behind you in the mirrors, and a
realistic engine sound in place of the BBC's. Everything is drawn from the game's own state, so
the cars, signs and track are exactly where the original puts them; with F12 off the game is the
original.

## Optimal Racing Line (Practice Mode, Hi-Res only)

In Hi-Res Practice mode, press **F5**, **C**, or **R** — or choose **Game › Racing Line (Practice)** — to cycle the
3D tarmac overlay:

- **Off**
- **Conservative** — safer line using the middle 60% of the tarmac with earlier braking zones.
- **Optimised** — minimum-curvature kerb-to-kerb racing line tuned against the untouched 6502 physics.

The ribbon is colour-coded: **green** for throttle on, **amber** for lift / turn-in, and **red**
for braking zones, with a bright crossbar marking the braking point. It is **strictly hidden**
during Qualifying and Race sessions, and in Classic mode.

## Track Demo Mode (Hi-Res with Commentary)

Choose **Game › Watch Track Demo (Hi-Res)** (or run `RevsApp --demo Silverstone`) to watch a
verified, deterministic hot lap on any of the six circuits with the Optimised racing line drawn
on the track and a separate floating **Demo Commentary** panel showing live speed, gear, revs,
throttle/brake bars, corner names, braking points and setup notes. Press **Escape**, close the
panel, or choose **Stop Demo** to return to the track menu.
