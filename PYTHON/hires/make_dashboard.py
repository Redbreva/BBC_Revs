"""
Builds the Hi-Res dashboard artwork for the F12 mode: a 1980s Formula 3
cockpit laid out exactly over the original BBC dashboard, so the game's own
needle, gear, steering and mirror logic can drive it.

    ../.venv/bin/python hires/make_dashboard.py

Everything is drawn in the original's coordinate system (320 x 208 "view"
units: mode 4 pixels, with the top of the BBC picture at y = 0) and rendered
at 6x, giving 1920 x 1248 images in hires/assets/:

    dash_base.png    everything that sits under the needle: tyres, suspension,
                     mirrors, body, instrument panel, dial faces, gear lever
    dash_glass.png   what sits over the needle: hub cap and the glass's shine
    dash_lamp.png    the red lamp above the rev counter, lit, alone: laid
                     over dash_base.png while CAS is on
    wheel.png        the steering wheel on its own, to be rotated about its
                     centre and drawn last
    layout.json      where the moving parts go (needle pivot and length,
                     wheel centre, gear number, mirror glass rectangles,
                     the CAS lamp)

The images are static bitmaps: the game never redraws them, it only draws
the moving parts over them.
"""

from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import pygame  # noqa: E402

OUT = Path(__file__).resolve().parent / "assets"
VIEW_W, VIEW_H = 320, 208
SCALE = 6                       # output pixels per view unit
SS = 2                          # supersampling while drawing
S = SCALE * SS

# --- layout, in view units (taken from the original dashboard) ---------------
TACHO = (160.0, 175.0, 33.0)            # centre x, y and radius of the rev counter
DIAL_SCALE = 0.8                        # rpm shown on the rev counter's face / the game's rpm
GAUGE_L = (100.0, 207.0, 27.0)          # the two half-hidden small dials
GAUGE_R = (220.0, 207.0, 27.0)
WHEEL = (160.0, 232.0, 110.0, 11.5)     # centre x, y, outer radius, rim thickness
GEAR = (280.0, 194.0, 10.5)             # gear lever knob
MIRROR_L = (3.0, 131.0, 35.0, 25.0)     # mirror housings: x, y, w, h
MIRROR_R = (282.0, 131.0, 35.0, 25.0)
BODY = [(107, 117), (213, 117), (320, 197), (320, 208), (0, 208), (0, 197)]

BODY_LIGHT, BODY_MID, BODY_DARK = (238, 238, 232), (196, 198, 196), (120, 124, 128)
RED = (196, 28, 24)

rng = random.Random(1985)


def px(v: float) -> int:
    return int(round(v * S))


def new_layer() -> pygame.Surface:
    return pygame.Surface((VIEW_W * S, VIEW_H * S), pygame.SRCALPHA)


def gradient(size, stops, horizontal=False) -> pygame.Surface:
    """A linear gradient through (position 0..1, colour) stops."""
    n = 256
    strip = pygame.Surface((n, 1) if horizontal else (1, n), pygame.SRCALPHA)
    for i in range(n):
        t = i / (n - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                f = (t - t0) / (t1 - t0) if t1 > t0 else 0
                c = [round(a + (b - a) * f) for a, b in zip(c0, c1)]
                break
        else:
            c = list(stops[-1][1])
        if len(c) == 3:
            c.append(255)
        strip.set_at((i, 0) if horizontal else (0, i), c)
    return pygame.transform.smoothscale(strip, size)


def radial(radius: int, stops) -> pygame.Surface:
    """A radial gradient: stops are (fraction of radius, colour), centre first."""
    s = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    for r in range(radius, 0, -1):
        t = r / radius
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                f = (t - t0) / (t1 - t0) if t1 > t0 else 0
                c = [round(a + (b - a) * f) for a, b in zip(c0, c1)]
                break
        else:
            c = list(stops[-1][1])
        pygame.draw.circle(s, c, (radius, radius), r)
    return s


def noise(size, grain: int, strength: int) -> pygame.Surface:
    """Soft random texture to multiply over a surface (white = no change)."""
    w, h = max(1, size[0] // grain), max(1, size[1] // grain)
    data = bytes(rng.randrange(256 - strength, 256) for _ in range(w * h))
    small = pygame.image.frombuffer(bytes(b for v in data for b in (v, v, v)), (w, h), "RGB")
    return pygame.transform.smoothscale(small, size)


def paint(dst, mask, fill, texture=None, at=(0, 0)):
    """Fill the shape in `mask` (white on clear) with a colour or a surface."""
    layer = pygame.Surface(mask.get_size(), pygame.SRCALPHA)
    if isinstance(fill, pygame.Surface):
        layer.blit(fill, (0, 0))
    else:
        layer.fill(fill)
    if texture is not None:
        layer.blit(texture, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    layer.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    dst.blit(layer, at)


def shadow(dst, mask, offset=(0, 0), blur=6.0, alpha=150, at=(0, 0)):
    """A soft dark shadow of the shape in `mask`."""
    sh = pygame.Surface(mask.get_size(), pygame.SRCALPHA)
    sh.fill((0, 0, 0, alpha))
    sh.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    sh = pygame.transform.gaussian_blur(sh, max(1, px(blur) // 2))
    dst.blit(sh, (at[0] + px(offset[0]), at[1] + px(offset[1])))


def glow(dst, mask, colour, blur=3.0, at=(0, 0)):
    """A soft light highlight in the shape of `mask`."""
    g = pygame.Surface(mask.get_size(), pygame.SRCALPHA)
    g.fill(colour)
    g.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    g = pygame.transform.gaussian_blur(g, max(1, px(blur) // 2))
    dst.blit(g, at)


def poly_mask(points, size=None) -> pygame.Surface:
    m = pygame.Surface(size or (VIEW_W * S, VIEW_H * S), pygame.SRCALPHA)
    pygame.draw.polygon(m, (255, 255, 255), [(px(x), px(y)) for x, y in points])
    return m


def ellipse_mask(cx, cy, rx, ry) -> pygame.Surface:
    m = new_layer()
    pygame.draw.ellipse(m, (255, 255, 255), (px(cx - rx), px(cy - ry), px(rx * 2), px(ry * 2)))
    return m


def rrect_mask(x, y, w, h, r) -> pygame.Surface:
    m = new_layer()
    pygame.draw.rect(m, (255, 255, 255), (px(x), px(y), px(w), px(h)), border_radius=px(r))
    return m


def font(size: float, name="dinalternate", bold=True) -> pygame.font.Font:
    path = pygame.font.match_font(name, bold=bold) or pygame.font.match_font("helveticaneue", bold=True)
    return pygame.font.Font(path, px(size))


def tube(dst, a, b, width, base=(150, 154, 160)):
    """A metal tube from a to b: dark edges, bright line along the top."""
    ax, ay, bx, by = px(a[0]), px(a[1]), px(b[0]), px(b[1])
    w = px(width)
    dark = tuple(int(c * 0.35) for c in base)
    pygame.draw.line(dst, dark, (ax, ay), (bx, by), w)
    pygame.draw.line(dst, base, (ax, ay - w // 6), (bx, by - w // 6), max(1, int(w * 0.62)))
    pygame.draw.line(dst, (236, 238, 242), (ax, ay - w // 4), (bx, by - w // 4), max(1, w // 5))


# ----------------------------------------------------------------------------
# The pieces
# ----------------------------------------------------------------------------

def draw_tyre(dst, side: int):
    """A front slick seen from the cockpit, partly off the edge of the screen:
    the tread is a broad band curving away over the top, with the inner
    sidewall facing the car."""
    cx = 9.0 if side < 0 else VIEW_W - 9.0
    cy, rx, ry = 176.0, 31.0, 27.0
    shadow(dst, ellipse_mask(cx, cy + 22, rx * 1.1, ry * 0.5), blur=9, alpha=190)
    m = ellipse_mask(cx, cy, rx, ry)
    # the tread: lit from above, so brightest where it curves over the top
    g = gradient(m.get_size(), [(0.0, (30, 30, 33)), ((cy - ry) / VIEW_H, (30, 30, 33)),
                                ((cy - ry * 0.80) / VIEW_H, (98, 98, 104)),
                                ((cy - ry * 0.45) / VIEW_H, (62, 62, 66)),
                                ((cy + ry * 0.1) / VIEW_H, (34, 34, 37)),
                                ((cy + ry) / VIEW_H, (10, 10, 11)), (1.0, (10, 10, 11))])
    paint(dst, m, g, noise(m.get_size(), S // 3, 60))
    # the inner sidewall: a darker crescent on the side nearest the car
    wall = ellipse_mask(cx - side * rx * 0.50, cy + 1.5, rx * 0.62, ry * 0.93)
    wall.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    cut = ellipse_mask(cx - side * rx * 0.86, cy + 1.5, rx * 0.62, ry * 0.93)
    keep = new_layer()
    keep.fill((255, 255, 255, 255))
    keep.blit(cut, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    wall.blit(keep, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    paint(dst, wall, gradient(wall.get_size(), [(0, (24, 24, 26)), ((cy - ry) / VIEW_H, (46, 46, 50)),
                                                ((cy + ry) / VIEW_H, (8, 8, 9)), (1, (8, 8, 9))]))
    # the shoulder between tread and sidewall catches a line of light
    edge = new_layer()
    pygame.draw.ellipse(edge, (255, 255, 255), (px(cx - side * rx * 0.50 - rx * 0.62), px(cy + 1.5 - ry * 0.93),
                                                px(rx * 1.24), px(ry * 1.86)), px(0.7))
    edge.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    top = new_layer()
    pygame.draw.rect(top, (255, 255, 255), (0, 0, VIEW_W * S, px(cy - ry * 0.1)))
    edge.blit(top, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    glow(dst, edge, (190, 190, 200, 120), blur=0.9)
    # sidewall lettering, a hint only
    f = font(3.0, "helveticaneue")
    img = f.render("AVON", True, (214, 190, 70))
    img = pygame.transform.rotozoom(img, 62 * side, 1.0)
    img.set_alpha(150)
    dst.blit(img, (px(cx - side * rx * 0.50) - img.get_width() // 2, px(cy - 4) - img.get_height() // 2))


def draw_suspension(dst, side: int):
    """Wishbones and the steering arm running out to the front upright."""
    ex = 30.0 if side < 0 else VIEW_W - 30.0        # at the wheel
    bx = 86.0 if side < 0 else VIEW_W - 86.0        # at the body
    sh = new_layer()
    for (y0, y1) in ((160, 148), (173, 158), (181, 168)):
        pygame.draw.line(sh, (0, 0, 0, 120), (px(ex), px(y0 + 5)), (px(bx), px(y1 + 5)), px(2.6))
    dst.blit(pygame.transform.gaussian_blur(sh, px(2)), (0, 0))
    tube(dst, (ex, 181), (bx, 168), 2.2, base=(92, 96, 104))      # lower wishbone
    tube(dst, (ex, 173), (bx, 158), 1.5, base=(128, 132, 138))    # steering arm
    tube(dst, (ex, 160), (bx, 148), 2.2, base=(160, 164, 170))    # upper wishbone


def draw_mirror(dst, rect, side: int):
    x, y, w, h = rect
    # stalk down to the body
    foot = (x + w * (0.72 if side < 0 else 0.28), y + h + 15)
    tube(dst, (x + w * 0.5, y + h - 2), foot, 2.4, base=(60, 62, 66))
    m = rrect_mask(x, y, w, h, 7)
    shadow(dst, m, offset=(1.5, 3), blur=5, alpha=150)
    paint(dst, m, gradient(m.get_size(), [(0, (14, 14, 15)), (y / VIEW_H, (72, 72, 76)),
                                          ((y + h * 0.5) / VIEW_H, (30, 30, 32)),
                                          ((y + h) / VIEW_H, (10, 10, 11)), (1, (10, 10, 11))]))
    # the glass: a neutral reflection, replaced by the live mirror view in game
    gx, gy, gw, gh = x + 3.2, y + 3.2, w - 6.4, h - 6.4
    g = rrect_mask(gx, gy, gw, gh, 4.5)
    paint(dst, g, gradient(g.get_size(), [(0, (150, 176, 206)), (gy / VIEW_H, (150, 176, 206)),
                                          ((gy + gh * 0.55) / VIEW_H, (196, 208, 216)),
                                          ((gy + gh * 0.56) / VIEW_H, (70, 78, 70)),
                                          ((gy + gh) / VIEW_H, (44, 46, 44)), (1, (44, 46, 44))]))
    rim = new_layer()
    pygame.draw.rect(rim, (255, 255, 255), (px(gx), px(gy), px(gw), px(gh)), px(0.5), border_radius=px(4.5))
    paint(dst, rim, (8, 8, 8, 255))
    return [gx, gy, gw, gh]


def draw_body(dst):
    """The top of the car ahead of the driver: scuttle, nose and screen lip."""
    m = poly_mask(BODY)
    shadow(dst, m, offset=(0, 2), blur=4, alpha=120)
    # lit from above and ahead: bright along the centre, falling away to the sides
    g = gradient(m.get_size(), [(0.0, BODY_DARK), (0.18, BODY_MID), (0.40, BODY_LIGHT),
                                (0.60, BODY_LIGHT), (0.82, BODY_MID), (1.0, BODY_DARK)], horizontal=True)
    paint(dst, m, g, noise(m.get_size(), S, 10))
    # fore-and-aft shading: darker towards the driver, where the screen shades it
    v = gradient(m.get_size(), [(0, (255, 255, 255, 0)), (117 / VIEW_H, (255, 255, 255, 40)),
                                (150 / VIEW_H, (120, 124, 130, 30)), (1, (30, 32, 36, 150))])
    v.blit(m, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    dst.blit(v, (0, 0))
    # panel line across the scuttle, with rivets
    line = new_layer()
    pygame.draw.line(line, (40, 42, 46, 150), (px(86), px(133)), (px(234), px(133)), px(0.45))
    pygame.draw.line(line, (255, 255, 255, 120), (px(86), px(133.5)), (px(234), px(133.5)), px(0.3))
    dst.blit(line, (0, 0))
    for i in range(13):
        rx = 92 + i * 11.4
        pygame.draw.circle(dst, (70, 72, 78), (px(rx), px(130.6)), px(0.62))
        pygame.draw.circle(dst, (232, 234, 238), (px(rx - 0.15), px(130.45)), px(0.3))
    # bright edge along the leading edge of the nose
    edge = new_layer()
    pygame.draw.line(edge, (255, 255, 255), (px(107), px(117.4)), (px(213), px(117.4)), px(0.8))
    glow(dst, edge, (255, 255, 255, 150), blur=1.2)
    # body sides: a dark return edge where the top rolls over
    for pts in ([(107, 117), (0, 197), (0, 201), (108, 119.5)], [(213, 117), (320, 197), (320, 201), (212, 119.5)]):
        paint(dst, poly_mask(pts), (62, 66, 72, 200))


def draw_screen(dst):
    """A low smoked perspex aeroscreen wrapped round the front of the cockpit."""
    outer = [(160 + 100 * math.cos(math.radians(a)), 232 - 100 * math.sin(math.radians(a)) - 4)
             for a in range(22, 159, 2)]
    inner = [(160 + 100 * math.cos(math.radians(a)), 232 - 100 * math.sin(math.radians(a)) + 9)
             for a in range(158, 21, -2)]
    m = poly_mask(outer + inner)
    paint(dst, m, gradient(m.get_size(), [(0, (150, 170, 190, 40)), (0.6, (120, 140, 160, 70)),
                                          (0.66, (70, 86, 104, 120)), (1, (40, 50, 62, 150))]))
    top = new_layer()
    pygame.draw.lines(top, (255, 255, 255), False, [(px(x), px(y)) for x, y in outer], px(0.55))
    glow(dst, top, (235, 245, 255, 200), blur=0.9)


def draw_panel(dst):
    """The instrument panel and its hood, inside the arc of the steering wheel."""
    cx, cy = 160.0, 232.0
    hood = ellipse_mask(cx, cy, 100, 100)
    shadow(dst, hood, offset=(0, -1), blur=5, alpha=170)
    paint(dst, hood, gradient(hood.get_size(), [(0, (34, 34, 36)), (136 / VIEW_H, (58, 58, 62)),
                                                (146 / VIEW_H, (18, 18, 19)), (1, (6, 6, 7))]),
          noise(hood.get_size(), S // 3, 70))
    # the padded rolled edge of the hood
    lip = new_layer()
    pygame.draw.ellipse(lip, (255, 255, 255), (px(cx - 100), px(cy - 100), px(200), px(200)), px(2.2))
    glow(dst, lip, (120, 120, 128, 110), blur=1.4)
    # the panel face itself, set back under the hood
    face = ellipse_mask(cx, cy, 93, 93)
    paint(dst, face, gradient(face.get_size(), [(0, (6, 6, 7)), (139 / VIEW_H, (6, 6, 7)),
                                                (158 / VIEW_H, (30, 30, 33)), (1, (22, 22, 24))]),
          noise(face.get_size(), S // 4, 90))


def dial_face(dst, cx, cy, r, numbers, start_value, units_per_turn, red_from=None,
              minor=2, label=None, number_size=5.2):
    """A black-faced instrument with a chrome bezel, white ticks and numerals.
    A value v sits at clock angle (v - start_value) * 360 / units_per_turn."""
    R = px(r)
    c = (px(cx), px(cy))
    ring = ellipse_mask(cx, cy, r + 2.6, r + 2.6)
    shadow(dst, ring, offset=(0, 1.6), blur=3.5, alpha=200)
    # chrome bezel: bright top-left, dark lower-right, with a hard reflection line
    bez = radial(px(r + 2.6), [(0, (20, 20, 22)), (0.90, (20, 20, 22)), (0.915, (250, 250, 252)),
                               (0.94, (150, 154, 160)), (0.965, (238, 240, 244)), (0.985, (90, 94, 100)),
                               (1.0, (30, 32, 36))])
    dst.blit(bez, (c[0] - px(r + 2.6), c[1] - px(r + 2.6)))
    sweep = gradient((px(r + 2.6) * 2, px(r + 2.6) * 2), [(0, (255, 255, 255, 70)), (0.45, (255, 255, 255, 0)),
                                                         (0.55, (0, 0, 0, 0)), (1, (0, 0, 0, 150))])
    hole = pygame.Surface(sweep.get_size(), pygame.SRCALPHA)
    pygame.draw.circle(hole, (255, 255, 255), (px(r + 2.6), px(r + 2.6)), px(r + 2.6))
    pygame.draw.circle(hole, (0, 0, 0, 0), (px(r + 2.6), px(r + 2.6)), R)
    sweep.blit(hole, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    dst.blit(sweep, (c[0] - px(r + 2.6), c[1] - px(r + 2.6)))
    # the face
    face = radial(R, [(0, (26, 26, 28)), (0.75, (14, 14, 15)), (1, (4, 4, 5))])
    dst.blit(face, (c[0] - R, c[1] - R))

    def at(value, radius):
        a = math.radians((value - start_value) * 360.0 / units_per_turn)
        return (cx + radius * math.sin(a), cy - radius * math.cos(a))

    lo, hi = numbers[0], numbers[-1]
    if red_from is not None:        # the red sector, as a band inside the ticks
        pts = [at(red_from + (hi - red_from) * i / 40, r * 0.93) for i in range(41)]
        pts += [at(red_from + (hi - red_from) * i / 40, r * 0.80) for i in range(40, -1, -1)]
        paint(dst, poly_mask(pts), (190, 26, 22, 255))
    steps = int(round((hi - lo) * minor))
    for i in range(steps + 1):
        v = lo + i / minor
        major = abs(v - round(v)) < 1e-6
        p0, p1 = at(v, r * 0.93), at(v, r * (0.78 if major else 0.85))
        pygame.draw.line(dst, (240, 240, 236), (px(p0[0]), px(p0[1])), (px(p1[0]), px(p1[1])),
                         px(0.95 if major else 0.5))
    f = font(number_size)
    for n in numbers:
        if n == lo and (hi - lo) >= units_per_turn:
            continue                 # a full-circle dial: first and last share a place
        img = f.render(str(n), True, (244, 244, 238))
        p = at(n, r * 0.62)
        dst.blit(img, (px(p[0]) - img.get_width() // 2, px(p[1]) - img.get_height() // 2))
    if label:
        small = font(2.5, "helveticaneue")
        for i, text in enumerate(label):
            img = small.render(text, True, (190, 190, 184))
            dst.blit(img, (c[0] - img.get_width() // 2, px(cy - r * 0.30 + i * 3.2)))


def dial_glass(dst, cx, cy, r, hub=3.4):
    """The hub cap over the needle, and the glass catching the light."""
    c = (px(cx), px(cy))
    cap = radial(px(hub), [(0, (70, 70, 74)), (0.55, (30, 30, 32)), (0.9, (12, 12, 13)), (1, (60, 60, 64))])
    dst.blit(cap, (c[0] - px(hub), c[1] - px(hub)))
    pygame.draw.circle(dst, (150, 150, 156), (c[0] - px(hub * 0.3), c[1] - px(hub * 0.35)), px(hub * 0.16))
    # a soft band of sky across the top of the glass, and a thin rim of light
    shine = pygame.Surface((px(r) * 2, px(r) * 2), pygame.SRCALPHA)
    pygame.draw.ellipse(shine, (255, 255, 255), (px(r * 0.18), px(r * 0.06), px(r * 1.64), px(r * 0.9)))
    cut = pygame.Surface(shine.get_size(), pygame.SRCALPHA)
    pygame.draw.circle(cut, (255, 255, 255), (px(r), px(r)), px(r * 0.97))
    pygame.draw.ellipse(cut, (0, 0, 0, 0), (px(-r * 0.25), px(r * 0.38), px(r * 2.5), px(r * 2.2)))
    shine.blit(cut, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    tint = gradient(shine.get_size(), [(0, (210, 228, 255, 34)), (0.5, (210, 228, 255, 5)), (1, (255, 255, 255, 0))])
    tint.blit(shine, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    dst.blit(pygame.transform.gaussian_blur(tint, px(0.5)), (c[0] - px(r), c[1] - px(r)))


def needle_static(dst, cx, cy, length, clock_deg, colour=(232, 232, 226)):
    a = math.radians(clock_deg)
    tip = (cx + length * math.sin(a), cy - length * math.cos(a))
    tail = (cx - length * 0.2 * math.sin(a), cy + length * 0.2 * math.cos(a))
    pygame.draw.line(dst, (0, 0, 0), (px(tail[0] + 0.4), px(tail[1] + 0.7)), (px(tip[0] + 0.4), px(tip[1] + 0.7)), px(1.0))
    pygame.draw.line(dst, colour, (px(tail[0]), px(tail[1])), (px(tip[0]), px(tip[1])), px(0.8))


def draw_switches(dst):
    """Toggle switches, the ignition light and a couple of labels on the panel."""
    small = font(2.0, "helveticaneue")
    for i, (x, name) in enumerate(((112, "IGN"), (121, "PUMP"), (199, "RAIN"), (208, "START"))):
        y = 160.0
        pygame.draw.circle(dst, (10, 10, 11), (px(x), px(y)), px(2.3))
        ring = radial(px(2.0), [(0, (40, 40, 44)), (0.6, (120, 124, 130)), (0.85, (230, 232, 236)), (1, (70, 72, 78))])
        dst.blit(ring, (px(x) - px(2.0), px(y) - px(2.0)))
        if name == "START":      # a push button
            dst.blit(radial(px(1.5), [(0, (210, 40, 34)), (0.7, (150, 18, 16)), (1, (60, 8, 8))]),
                     (px(x) - px(1.5), px(y) - px(1.5)))
        else:                    # a toggle, up or down
            up = i % 2 == 0
            tip = (x + 0.5, y + (-3.6 if up else 3.2))
            pygame.draw.line(dst, (40, 42, 46), (px(x), px(y)), (px(tip[0]), px(tip[1])), px(1.5))
            pygame.draw.line(dst, (214, 216, 222), (px(x - 0.2), px(y)), (px(tip[0] - 0.2), px(tip[1])), px(0.8))
            pygame.draw.circle(dst, (236, 238, 242), (px(tip[0]), px(tip[1])), px(0.95))
        img = small.render(name, True, (170, 170, 164))
        dst.blit(img, (px(x) - img.get_width() // 2, px(y + 4.6)))
    draw_lamp(dst, lit=False)


# The red lamp above the rev counter shows computer assisted steering (CAS):
# the game lights it while CAS is on, as the BBC dashboard's small mark under
# the 12. dash_base.png has it dark; dash_lamp.png is the lit lamp and its
# glow alone (transparent elsewhere), laid over the dashboard while CAS is on.
LAMP = (160.0, 136.4)


def draw_lamp(dst, lit: bool):
    x, y = LAMP
    if lit:
        halo = new_layer()
        pygame.draw.circle(halo, (255, 255, 255), (px(x), px(y)), px(2.6))
        glow(dst, halo, (255, 60, 30, 120), blur=2.4)
        dst.blit(radial(px(1.7), [(0, (255, 214, 190)), (0.45, (250, 70, 40)), (0.9, (150, 16, 10)),
                                  (1, (40, 40, 44))]),
                 (px(x) - px(1.7), px(y) - px(1.7)))
    else:                       # a dark red lens with a glint of light on it
        dst.blit(radial(px(1.7), [(0, (96, 26, 22)), (0.5, (62, 12, 10)), (0.9, (34, 6, 5)), (1, (40, 40, 44))]),
                 (px(x) - px(1.7), px(y) - px(1.7)))
        pygame.draw.circle(dst, (170, 120, 112), (px(x - 0.55), px(y - 0.6)), px(0.35))


def lamp_overlay(unlit: pygame.Surface, lit: pygame.Surface) -> pygame.Surface:
    """The lit lamp alone: the pixels where the lit dashboard differs from
    the dark one, transparent everywhere else (at output size)."""
    out = pygame.Surface(unlit.get_size(), pygame.SRCALPHA)
    cx, cy, r = round(LAMP[0] * SCALE), round(LAMP[1] * SCALE), 10 * SCALE
    for yy in range(cy - r, cy + r):
        for xx in range(cx - r, cx + r):
            c = lit.get_at((xx, yy))
            if c != unlit.get_at((xx, yy)):
                out.set_at((xx, yy), c)
    return out


def draw_gear_lever(dst):
    """The gear lever at the driver's right hand; the game writes the gear on
    its knob."""
    gx, gy, gr = GEAR
    base = (gx - 6, 208.0)
    m = ellipse_mask(gx - 5, 207, 13, 5.5)
    paint(dst, m, gradient(m.get_size(), [(0, (20, 20, 22)), (0.98, (44, 44, 48)), (1, (8, 8, 9))]))
    tube(dst, base, (gx - 0.5, gy + 4), 2.6, base=(170, 174, 180))
    knob = ellipse_mask(gx, gy, gr, gr)
    shadow(dst, knob, offset=(1.5, 3), blur=4, alpha=170)
    ball = radial(px(gr), [(0, (92, 92, 98)), (0.45, (40, 40, 44)), (0.85, (12, 12, 13)), (1, (34, 34, 38))])
    dst.blit(ball, (px(gx) - px(gr) - px(1.6), px(gy) - px(gr) - px(2.2)))
    ball2 = radial(px(gr), [(0, (30, 30, 33)), (0.8, (16, 16, 18)), (0.93, (8, 8, 9)), (1, (60, 62, 68))])
    cut = pygame.Surface(ball2.get_size(), pygame.SRCALPHA)
    pygame.draw.circle(cut, (255, 255, 255), (px(gr), px(gr)), px(gr))
    ball2.blit(cut, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    dst.blit(ball2, (px(gx) - px(gr), px(gy) - px(gr)))
    # the flat top where the gear number goes: an engraved white disc
    disc = radial(px(gr * 0.7), [(0, (246, 246, 240)), (0.8, (226, 226, 220)), (0.94, (150, 150, 146)), (1, (30, 30, 32))])
    dst.blit(disc, (px(gx) - px(gr * 0.7), px(gy) - px(gr * 0.7)))
    hl = new_layer()
    pygame.draw.ellipse(hl, (255, 255, 255), (px(gx - gr * 0.75), px(gy - gr * 0.95), px(gr * 0.9), px(gr * 0.4)))
    glow(dst, hl, (255, 255, 255, 60), blur=1.5)


def make_wheel() -> pygame.Surface:
    """The steering wheel on its own square image, centred, pointing straight
    ahead: suede rim, three drilled alloy spokes, a red band at the top."""
    cx0, cy0, R, t = WHEEL
    size = px(R * 2 + 6)
    c = size // 2
    w = pygame.Surface((size, size), pygame.SRCALPHA)

    def ring(r_out, r_in):
        m = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(m, (255, 255, 255), (c, c), px(r_out))
        pygame.draw.circle(m, (0, 0, 0, 0), (c, c), px(r_in))
        return m

    rim = ring(R, R - t)
    shadow(w, rim, offset=(0, 2.5), blur=4, alpha=170)
    # spokes first, so the rim sits over their ends
    for ang in (90, 210, 330):          # clock angles: 3 o'clock, 7 and 11... see below
        a = math.radians(ang)
        # spokes at 9, 3 and 6 o'clock when the wheel is straight
    for clock in (90, 270, 180):
        a = math.radians(clock)
        dx, dy = math.sin(a), -math.cos(a)
        nx, ny = -dy, dx
        r0, r1, half0, half1 = 17.0, R - t * 0.6, 8.0, 5.0
        pts = [(c + px(dx * r0 + nx * half0), c + px(dy * r0 + ny * half0)),
               (c + px(dx * r1 + nx * half1), c + px(dy * r1 + ny * half1)),
               (c + px(dx * r1 - nx * half1), c + px(dy * r1 - ny * half1)),
               (c + px(dx * r0 - nx * half0), c + px(dy * r0 - ny * half0))]
        m = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.polygon(m, (255, 255, 255), pts)
        shadow(w, m, offset=(0, 2), blur=3, alpha=150)
        paint(w, m, gradient((size, size), [(0, (214, 216, 222)), (0.5, (150, 154, 160)), (1, (96, 100, 106))]),
              noise((size, size), S // 2, 26))
        for k in range(5):              # lightening holes
            rr = r0 + (r1 - r0) * (0.22 + k * 0.15)
            hr = 3.0 - k * 0.32
            hx, hy = c + px(dx * rr), c + px(dy * rr)
            pygame.draw.circle(w, (18, 18, 20), (hx, hy), px(hr))
            pygame.draw.circle(w, (236, 238, 242), (hx, hy), px(hr), px(0.3))
    # the boss
    boss = radial(px(19), [(0, (32, 32, 35)), (0.7, (20, 20, 22)), (0.9, (120, 124, 130)), (1, (40, 42, 46))])
    w.blit(boss, (c - px(19), c - px(19)))
    for k in range(6):
        a = math.radians(k * 60 + 30)
        pygame.draw.circle(w, (200, 204, 210), (c + px(13 * math.sin(a)), c - px(13 * math.cos(a))), px(1.3))
        pygame.draw.circle(w, (40, 42, 46), (c + px(13 * math.sin(a)), c - px(13 * math.cos(a))), px(0.6))
    # the rim: black suede, round in section (dark edges, soft sheen in the middle)
    tex = noise((size, size), S // 4, 110)
    paint(w, rim, (30, 30, 32, 255), tex)
    for r_mid, width, alpha in ((R - t * 0.5, t * 0.62, 40), (R - t * 0.42, t * 0.3, 34)):
        hl = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(hl, (255, 255, 255), (c, c), px(r_mid + width / 2), px(width))
        glow(w, hl, (200, 200, 210, alpha), blur=1.6)
    for r_edge, colour in ((R - 0.35, (0, 0, 0, 170)), (R - t + 0.35, (0, 0, 0, 190))):
        e = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(e, colour, (c, c), px(r_edge + 0.5), px(1.0))
        w.blit(pygame.transform.gaussian_blur(e, px(0.5)), (0, 0))
    # the red band at top dead centre, with its stitching
    band = pygame.Surface((size, size), pygame.SRCALPHA)
    pts = [(c + px((R + 0.2) * math.sin(math.radians(a))), c - px((R + 0.2) * math.cos(math.radians(a))))
           for a in (-2.6, -1.3, 0, 1.3, 2.6)]
    pts += [(c + px((R - t - 0.2) * math.sin(math.radians(a))), c - px((R - t - 0.2) * math.cos(math.radians(a))))
            for a in (2.9, 1.45, 0, -1.45, -2.9)]
    pygame.draw.polygon(band, (255, 255, 255), pts)
    paint(w, band, gradient((size, size), [(0, (120, 14, 12)), (0.02, (216, 36, 30)), (0.06, (150, 18, 16)),
                                           (1, (150, 18, 16))]))
    return w


def build():
    pygame.init()
    pygame.display.set_mode((8, 8))
    OUT.mkdir(parents=True, exist_ok=True)
    base = new_layer()
    for side in (-1, 1):
        draw_tyre(base, side)
        draw_suspension(base, side)
    mirrors = [draw_mirror(base, MIRROR_L, -1), draw_mirror(base, MIRROR_R, 1)]
    draw_body(base)
    draw_screen(base)
    draw_panel(base)
    # The rev counter: the needle moves exactly as the original's (a full
    # turn is 12,000 of the game's rpm, revCount / 16.89 thousand, 6,000 at
    # the top), but the face is marked for a 1980s Formula 3 engine: a
    # restricted 2-litre four making about 170 bhp at 6,000 rpm and revving
    # to about 6,500. The game's revs are shown at DIAL_SCALE of their value,
    # set (with Mark, 14 November 2026) so that where the needle sits flat
    # out on a straight (revCount about 137) reads 6,500, the middle of the
    # red; the self-driver changes up at about 5,250 (revCount 111), just
    # past twelve o'clock, and idle (40) reads about 1,900. The engine sound
    # still follows the game's own rpm
    dial_face(base, *TACHO, numbers=list(range(0, 8)), start_value=6 * DIAL_SCALE,
              units_per_turn=12 * DIAL_SCALE, red_from=6.0, label=("RPM", "x 1000"),
              number_size=5.4)
    dial_face(base, *GAUGE_L, numbers=[0, 20, 40, 60, 80, 100], start_value=50, units_per_turn=260,
              minor=0.1, number_size=3.6, label=None)
    dial_face(base, *GAUGE_R, numbers=[40, 60, 80, 100, 120], start_value=80, units_per_turn=210,
              minor=0.1, red_from=105, number_size=3.6, label=None)
    needle_static(base, GAUGE_L[0], GAUGE_L[1], GAUGE_L[2] * 0.8, 14)
    needle_static(base, GAUGE_R[0], GAUGE_R[1], GAUGE_R[2] * 0.8, -6)
    small = font(2.3, "helveticaneue")
    for (gx, gy, gr), text in ((GAUGE_L, "OIL"), (GAUGE_R, "WATER")):
        img = small.render(text, True, (190, 190, 184))
        base.blit(img, (px(gx) - img.get_width() // 2, px(gy - gr * 0.30)))
    draw_switches(base)
    draw_gear_lever(base)

    glass = new_layer()
    dial_glass(glass, *TACHO)
    dial_glass(glass, *GAUGE_L, hub=2.6)
    dial_glass(glass, *GAUGE_R, hub=2.6)

    wheel = make_wheel()

    def save(surf, name):
        w, h = surf.get_width() // SS, surf.get_height() // SS
        pygame.image.save(pygame.transform.smoothscale(surf, (w, h)), str(OUT / name))

    lit_base = base.copy()
    draw_lamp(lit_base, lit=True)

    def small(surf):
        return pygame.transform.smoothscale(surf, (surf.get_width() // SS, surf.get_height() // SS))

    pygame.image.save(lamp_overlay(small(base), small(lit_base)), str(OUT / "dash_lamp.png"))
    save(base, "dash_base.png")
    save(glass, "dash_glass.png")
    save(wheel, "wheel.png")
    layout = {
        "scale": SCALE,
        "view": [VIEW_W, VIEW_H],
        "note": "all positions are in view units (BBC mode 4 pixels); multiply by scale for image pixels",
        "rev_needle": {"pivot": TACHO[:2], "length": TACHO[2] * 0.86,
                       "clock_degrees": "((revCount * 0.75 - 76) mod 152) * 360 / 152, revCount >= 30"},
        "wheel": {"centre": WHEEL[:2], "image_centre_is_rotation_centre": True},
        "gear_number": {"centre": GEAR[:2], "height": GEAR[2] * 1.05},
        "mirror_glass": {"left": mirrors[0], "right": mirrors[1]},
        "cas_lamp": {"centre": list(LAMP), "lit_image": "dash_lamp.png",
                     "lit_when": "configAssist bit 7 (CAS on)"},
    }
    (OUT / "layout.json").write_text(json.dumps(layout, indent=1))
    print("wrote", ", ".join(p.name for p in sorted(OUT.iterdir())))


if __name__ == "__main__":
    build()
