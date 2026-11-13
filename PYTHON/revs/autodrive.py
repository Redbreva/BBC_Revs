"""
The self-driving tutorial: the game drives a lap so you can learn the
circuit (where to brake, how fast each bend goes, where to accelerate), at
one of three levels.

It drives the way a player with a controller does. AutoDriver is a Pad
(revs/pad.py) whose stick and pedals are worked out each frame instead of
read from a controller, so the game drives the car through its own analogue
joystick code, and nothing here writes to the game's memory.

What it reads (all measured or read from the game, not guessed):

  * Where the car is: the game keeps the 40 segments around the car in its
    segment buffer (x/zSegmentCoordI/O, the inner and outer verge of each,
    3 bytes an entry, 120 round, built the way the car faces), on the same
    scale as the car's own position (the top and high bytes of
    x/zPlayerCoord), with the car's entry (playerSegmentIndex), the
    furthest ahead (frontSegmentIndex), its heading (playerYawAngle: 0
    along +z, rising towards +x) and whether it faces backwards
    (directionFacing).
  * Steering: pure pursuit along the middle of the road. The curvature
    that arcs through a point on it a little ahead (further at speed) is
    turned into a wheel position: the wheel turns the car with curvature
    WHEEL_CURVE per unit, the same at every speed (measured). The joystick
    sets the wheel to the stick's distance from centre, squared, a quarter
    as much unless SPACE is held (ProcessDrivingKeys), so stick_for undoes
    that and holds SPACE for more than a quarter lock. The wheel is never
    asked for more than the grip holds at the car's speed.
  * Grip: the tyres' grip grows with speed up to the driving model's cap
    (the wings' downforce, wingSetting * min(53, playerSpeedHi)), so speed
    times curvature has a ceiling (GRIP, measured for wings 20/20, scaled by
    the wings actually set) below the cap, and speed squared times curvature
    above it. (The computer cars are not driven by the physics at all: they
    are moved along the track at a set pace, so their section speeds are no
    guide for the player's car.)
  * Speed: the bends in the 32 segments ahead each allow the speed whose
    grip holds them; braking at BRAKE (speed squared per unit of distance)
    must reach each in time; and the car never goes faster than the grip
    allows for the arc it is steering now (so it does not accelerate out
    of a bend while still turning hard to regain the line).
  * Gears: up near the top of the rev range, down near the bottom.

The levels change only how the car takes the bends (LEVELS):

  * Pro: every bend at its grip speed, braking planned at BRAKE.
  * Competent: bends at 90% of it, braking planned more gently.
  * Novice, as a novice drives (Mark's description): too slow, too early
    and too hard for the sharp corners (75% of their speed, braking planned
    to start very early, always full pressure, and slowing below the target
    before letting off), but hardly slowing for the gentle bends (taken at
    the Pro speed, which is still within the grip).

Checked with tools/autodrive_test.py: every level laps all six tracks with
no offs. It drives down the middle of the road with margin, so it is slower
than the game's Professional lap times (about 15 to 20%).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from . import symbols as S
from .pad import Pad

PLAYER = 23                         # the player's object in the track position tables

# Offline minimum-curvature racing lines (lateral fraction u in [0, 1] from
# inner verge to outer verge, per circuit segment), keyed by track name and
# matched at runtime by the circuit's unique trackLength.
_LINES_FILE = Path(__file__).with_name("racing_lines.json")
_RACING_LINES: dict[str, list[float]] = (
    json.loads(_LINES_FILE.read_text()) if _LINES_FILE.exists() else {}
)
_TRACK_BY_LENGTH = {
    914: "BrandsHatch",
    719: "DoningtonPark",
    982: "Nurburgring",
    819: "OultonPark",
    1024: "Silverstone",
    686: "Snetterton",
}

# Per level: sharp corners at this share of their grip speed, gentle bends
# at this share, braking planned at this (speed squared per unit of
# distance), full brake pressure always, and slowing this far below the
# target before letting off
LEVELS = {
    "Pro":       dict(sharp=1.0, gentle=1.0, brake=6.5, full_brake=False, overslow=0),
    "Competent": dict(sharp=0.9, gentle=0.9, brake=6.0, full_brake=False, overslow=0),
    "Novice":    dict(sharp=0.75, gentle=1.0, brake=5.0, full_brake=True, overslow=8),
}
SHARP = 80              # a bend whose grip speed is below this (cars' units) is sharp


def _s16(v: int) -> int:
    return v - 0x10000 if v & 0x8000 else v


def player_xz(m) -> tuple[int, int]:
    """The player's position (x, z), on the segment buffer's scale (the
    top and high bytes of xPlayerCoord and zPlayerCoord)."""
    return (_s16((m[S.xPlayerCoordTop] << 8) | m[S.xPlayerCoordHi]),
            _s16((m[S.zPlayerCoordTop] << 8) | m[S.zPlayerCoordHi]))


def stick_for(wheel: float) -> dict:
    """The joystick for a wheel position (steeringHi, signed: positive to
    the right). ProcessDrivingKeys squares the stick's distance from centre
    (0 to 127) and divides by 256, and by 4 more unless SPACE is held: so
    up to 15.75 without SPACE and 63 with it."""
    w = abs(wheel)
    space = w > 15
    stick = min(1.0, math.sqrt(w / (63.0 if space else 15.75)))
    return dict(steer=math.copysign(stick, wheel), start=space)


def car_speed(m) -> int:
    """The player's speed in the computer cars' units (carSpeedHi), as the
    game converts it (UpdateVelocity): playerSpeedHi * 33 / 256 + 2 *
    playerSpeedHi, about 2.13 times."""
    v = m[S.playerSpeedHi]
    return (v * 33 >> 8) + 2 * v


class AutoDriver(Pad):
    """A virtual controller that drives. mc is read each frame (never written)."""

    def __init__(self, mc, level: str = "Pro"):
        self.mc = mc
        self.level = level
        self.style = LEVELS[level]
        self.state: dict = {}
        self.shift_wait = 0
        self.steer = 0.0
        self.slowing = False            # (Novice) braking down past the target
        super().__init__()

    # Pad looks for a real controller; we are always connected
    def find(self):
        self.ctrl = None
        self.retry = 0

    def handle_event(self, e):
        pass

    # -- where the car is on the track ---------------------------------------

    def _point(self, i: int, side: str) -> tuple[int, int]:
        """Verge point (x, z) of segment buffer entry i (side "I" or "O")."""
        m = self.mc.mem
        return (_s16(m[getattr(S, f"xSegmentCoord{side}Hi") + i] << 8
                     | m[getattr(S, f"xSegmentCoord{side}Lo") + i]),
                _s16(m[getattr(S, f"zSegmentCoord{side}Hi") + i] << 8
                     | m[getattr(S, f"zSegmentCoord{side}Lo") + i]))

    def _racing_line(self) -> list[float] | None:
        m = self.mc.mem
        length = m[S.trackLength] | (m[S.trackLength + 1] << 8)
        name = _TRACK_BY_LENGTH.get(length)
        line = _RACING_LINES.get(name) if name else None
        return line if line and len(line) == length else None

    def path(self) -> list[tuple[float, float]]:
        """The racing line (or middle of the road if none is loaded) from the
        car's segment forwards, over the 32 segments the buffer holds ahead."""
        m = self.mc.mem
        line = self._racing_line()
        obj_seg = m[S.objectSegmentLo + PLAYER] | (m[S.objectSegmentHi + PLAYER] << 8)
        here = m[S.playerSegmentIndex]
        ahead = (m[S.frontSegmentIndex] - here) % 120 // 3
        out = []
        for k in range(ahead + 1):
            i = (here + 3 * k) % 120
            (xi, zi), (xo, zo) = self._point(i, "I"), self._point(i, "O")
            if line:
                dx = (xo - xi + 32768) % 65536 - 32768
                dz = (zo - zi + 32768) % 65536 - 32768
                u = line[(obj_seg + k) % len(line)]
                out.append((xi + u * dx, zi + u * dz))
            else:
                out.append(((xi + xo) / 2, (zi + zo) / 2))
        return out

    def aim(self, pts, speed: int) -> tuple[float, float]:
        """Pure pursuit: the point on the path at least the look-ahead
        distance from the car (further at speed), and the angle to it from
        the car's heading (radians, positive to the right), and its distance."""
        m = self.mc.mem
        x, z = player_xz(m)
        reach = LOOK_MIN + speed * LOOK_PER_SPEED
        target = pts[-1]
        for p in pts[1:]:
            if math.dist(p, (x, z)) >= reach:
                target = p
                break
        heading = ((m[S.playerYawAngleHi] << 8) | m[S.playerYawAngleLo]) * 2 * math.pi / 65536
        bearing = math.atan2(target[0] - x, target[1] - z)
        alpha = (bearing - heading + math.pi) % (2 * math.pi) - math.pi
        return alpha, math.dist(target, (x, z))

    # -- grip and speed ------------------------------------------------------

    def grip_curvature(self, speed: float) -> float:
        """The tightest curvature the car holds at this speed (per unit of
        distance), with the wings actually set (wingSetting, 90 to 218: GRIP
        was measured at 154, wings 20/20)."""
        m = self.mc.mem
        wings = (m[S.wingSetting] + m[S.wingSetting + 1]) / 2 / 154
        v = max(speed, 1.0)
        return GRIP * wings * min(v, GRIP_CAP) / (v * v)

    def speed_for(self, kappa: float) -> float:
        """The fastest speed whose grip holds curvature kappa."""
        lo, hi = 1.0, 255.0
        for _ in range(20):
            mid = (lo + hi) / 2
            if self.grip_curvature(mid) >= kappa:
                lo = mid
            else:
                hi = mid
        return lo

    def target_speed(self, pts) -> int:
        """The fastest speed from which the car can brake to every bend
        ahead in time: each bend (how much the path turns from one segment
        to the next, over their length) allows its grip speed, taken at the
        level's share for a sharp or a gentle bend, and braking is planned
        at the level's rate. In the cars' speed units; 255: flat out."""
        style = self.style
        best = 255.0
        travelled = 0.0
        for a, b, c in zip(pts, pts[1:], pts[2:]):
            d1, d2 = math.dist(a, b), math.dist(b, c)
            if d1 and d2:
                t1 = math.atan2(b[0] - a[0], b[1] - a[1])
                t2 = math.atan2(c[0] - b[0], c[1] - b[1])
                turn = abs((t2 - t1 + math.pi) % (2 * math.pi) - math.pi)
                kappa = turn / ((d1 + d2) / 2)
                if kappa > 1e-6:
                    v = self.speed_for(kappa)
                    v *= style["sharp"] if v < SHARP else style["gentle"]
                    # (the bend is at b, d1 further on)
                    best = min(best, math.sqrt(v * v + style["brake"] * (travelled + d1)))
            travelled += d1
        return 255 if best >= 255 else int(best)

    # -- the controller ------------------------------------------------------

    def read(self) -> dict:
        mc, m = self.mc, self.mc.mem
        if mc.ula_ctrl & 2:                         # in the menus: hands off
            return {}
        gear = m[S.gearNumber]                      # 0 reverse, 1 neutral, 2 first...
        speed = car_speed(m)
        revs = m[S.revCount]
        out = dict(steer=0.0, throttle=0.0, brake=0.0, fire=False, starter=False,
                   start=False, r1=False, l1=False)
        if not m[S.engineStatus] & 0x80:
            # Start in neutral (L1 changes down at a lift), then the starter
            if gear > 1:
                out["l1"] = True
            else:
                out["starter"] = True
            return out

        backwards = bool(m[S.directionFacing] & 0x80)
        pts = self.path()
        alpha, dist = self.aim(pts, speed)
        # The curvature that arcs through the aim point, as a wheel
        # position, held within the grip
        kappa = 2 * math.sin(alpha) / max(dist, 1.0)
        most = self.grip_curvature(speed) / WHEEL_CURVE
        wheel = max(-most, min(most, kappa / WHEEL_CURVE, 63), -63)
        out.update(stick_for(wheel))

        target = self.target_speed(pts)
        # Never faster than the grip allows for the arc being steered now
        if abs(kappa) > 1e-6:
            target = min(target, int(self.speed_for(abs(kappa))))
        if backwards or abs(math.degrees(alpha)) > LOST:
            # Facing the wrong way, or lost: slow, and turn round
            target = min(target, TURN_SPEED)
            if backwards:
                out.update(stick_for(63))
        self.steer = out["steer"]

        style = self.style
        if gear <= 1:
            # Neutral: rev up, then into first
            out["throttle"] = 1.0
            if revs > LAUNCH_REVS and not self.shift_wait:
                out["r1"] = True
                self.shift_wait = SHIFT_GAP
        elif self.slowing or speed > target + 1:
            # Braking; a novice keeps braking until well under the target.
            # When already turning in hard (|wheel| > 12), cap brake pressure
            # at 0.6 so the rear tyres do not overload and spin.
            self.slowing = style["overslow"] > 0 and speed > target - style["overslow"]
            if style["full_brake"] or (speed > target + 12 and abs(wheel) <= 12):
                out["brake"] = 1.0
            else:
                out["brake"] = 0.6
        elif target == 255 or speed < target - 4:
            out["throttle"] = 1.0
        else:
            out["throttle"] = 0.3

        if self.shift_wait:
            self.shift_wait -= 1
        elif gear >= 2:
            if revs > UP_REVS and gear < TOP_GEAR and out["throttle"] >= 1.0:
                out["r1"] = True
                self.shift_wait = SHIFT_GAP
            elif revs < DOWN_REVS and gear > 2:
                out["l1"] = True
                self.shift_wait = SHIFT_GAP
        self.state = dict(target=target, speed=speed, gear=gear, revs=revs,
                          yaw=math.degrees(alpha), backwards=backwards)
        return out


# Measured, then checked by driving all six tracks with tools/autodrive_test.py
WHEEL_CURVE = 0.0565 / 1000     # curvature per unit of wheel (the same at every speed)
GRIP = 0.045            # speed * curvature the tyres hold, wings 20/20 (cars' speed units)
GRIP_CAP = 113          # speed (cars' units) beyond which the downforce stops growing
LOOK_MIN = 350          # look-ahead distance at a crawl (track units)
LOOK_PER_SPEED = 3      # and this much more per unit of speed
LOST = 100              # degrees off the aim beyond which the car is lost: slow right down
TURN_SPEED = 25         # speed to turn round or regain the line at
LAUNCH_REVS = 60        # revs to pull away from neutral at
UP_REVS = 110           # change up above these revs (at full throttle)
DOWN_REVS = 60          # change down below these
TOP_GEAR = 6            # gear number of top (fifth) gear
SHIFT_GAP = 30          # frames between gear changes
