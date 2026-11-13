"""
Shows what the drawing interface (revs/scene.py) records, next to the BBC
picture, so you can see the scene carries the whole track view.

    ../.venv/bin/python tools/scene_view.py OUT FRAME[,FRAME...] [--track=NAME] [--seed=N]

plays the random-input session of tools/equiv_trace.py (the game as the
window plays it) on the native runner and, at each FRAME that is on the
track, saves OUT_<frame>.png: the BBC picture on the left, and on the right
the last pass's scene drawn in plain shapes (sky and grass from the horizon,
the road between the track's edges, the four verge edges, objects as boxes
sized by their scale, the mirror segments, the two text lines and the
dashboard values). The Hi-Res renderer will draw from the same scene.

A developer tool only: the game does not use it.
"""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

from revs.oracle import video  # noqa: E402


# Where the BBC puts the track view in its 320x256 frame: track line 79 (the
# top) is on display line 80, two lines into character row 10, which the
# renderer places 16 lines down
TOP = 96
SKY, GRASS, ROAD = (40, 60, 200), (30, 140, 40), (90, 90, 90)
EDGE = {0: (220, 220, 220), 1: (240, 240, 240), 2: (240, 240, 240), 3: (220, 220, 220)}
CAR = [(220, 40, 40), (40, 40, 220), (230, 230, 230), (230, 200, 40)]


def _x(yaw: float) -> float:
    """Frame x (0 to 320) for a yaw in the verge buffer's units (pixel
    column yaw / 64 + 80 of the view's 160, two frame pixels each)."""
    return 2 * (80 + yaw / 64)


def _y(line: float) -> float:
    return TOP + 79 - line


class ScenePreview:
    """The scene drawn in plain shapes."""

    def __init__(self):
        self.font = None

    def frame(self, mc, start, log, teletext) -> pygame.Surface:
        s = getattr(mc, "scene_shown", None)
        if mc.ula_ctrl & 0x02 or s is None:
            return video.render(mc, start, log, teletext)
        if self.font is None:
            pygame.font.init()
            self.font = pygame.font.SysFont("Menlo", 9)
        surf = pygame.Surface((video.W, video.H))
        surf.fill((0, 0, 0))
        # Sky and ground, line by line, from the horizon
        for line in range(80):
            colour = SKY if line > s.horizon else GRASS
            if s.fence:
                colour = (150, 110, 60) if line > s.horizon else GRASS
            pygame.draw.line(surf, colour, (0, _y(line)), (319, _y(line)))
        if not s.fence:
            # The road between the track's edges (types 1 and 2), segment by
            # segment, then all four edges
            left = next((e for e in s.edges if e.kind == 1), None)
            right = next((e for e in s.edges if e.kind == 2), None)
            if left and right:
                pts = ([(_x(p[0]), _y(p[1])) for p in left.points]
                       + [(_x(p[0]), _y(p[1])) for p in reversed(right.points)])
                if len(pts) >= 3:
                    pygame.draw.polygon(surf, ROAD, pts)
            for e in s.edges:
                for a, b in zip(e.points, e.points[1:]):
                    if b[3]:
                        pygame.draw.line(surf, EDGE[e.kind], (_x(a[0]), _y(a[1])),
                                         (_x(b[0]), _y(b[1])), 2 if e.kind in (1, 2) else 1)
            # Objects, furthest first, as boxes sized by their scale
            for o in s.objects:
                size = max(2, o.scale_up // 4)
                cx, cy = 2 * o.x, _y(o.y)
                colour = (240, 240, 120) if o.kind >= 20 else CAR[o.number & 3]
                pygame.draw.rect(surf, colour, (cx - size, cy - size, 2 * size, size + 1))
        # Mirrors: six segments, a block where a car shows
        for seg in range(6):
            x = 8 + seg * 18 if seg < 3 else 206 + (seg - 3) * 18
            pygame.draw.rect(surf, (120, 160, 200), (x, 100, 16, 10), 1)
            car = s.mirrors.get(seg)
            if car:
                pygame.draw.rect(surf, (200, 40, 40), (x + 2, 102, 12, 6))
        # The two text lines
        rows = {}
        for (col, row), code in s.text.items():
            rows.setdefault(row, {})[col] = code
        for i, row in enumerate(sorted(rows)[:2]):
            line = "".join(chr(rows[row].get(c, 32)) if 32 <= rows[row].get(c, 32) < 127 else " "
                           for c in range(40))
            surf.blit(self.font.render(line, True, (255, 255, 255)), (4, 18 + 10 * i))
        # The dashboard, as numbers
        d = s.dashboard
        gear = {0: "R", 1: "N"}.get(d.get("gear", 1), str(d.get("gear", 1) - 1))
        text = (f"revs {d.get('revs', 0):3}  gear {gear}  speed {d.get('speed', 0):3}  "
                f"steer {d.get('steering', (0, 0))[0]:3}  CAS {'on' if d.get('assist') else 'off'}")
        pygame.draw.rect(surf, (20, 20, 20), (0, 180, 320, 40))
        surf.blit(self.font.render(text, True, (230, 230, 230)), (6, 188))
        surf.blit(self.font.render("scene: what a Hi-Res renderer is given",
                                   True, (150, 150, 150)), (6, 202))
        return surf


def main():
    out = sys.argv[1]
    frames = {int(f) for f in sys.argv[2].split(",")}
    opts = dict(a.lstrip("-").split("=", 1) for a in sys.argv[3:] if "=" in a)
    preview = ScenePreview()
    original = video.render

    def render(mc, start, log, teletext):
        surf = original(mc, start, log, teletext)
        if mc.frames in frames:
            if mc.ula_ctrl & 0x02:
                print(f"frame {mc.frames}: in the menus, not saved")
            else:
                both = pygame.Surface((2 * video.W, video.H))
                both.blit(surf, (0, 0))
                both.blit(preview.frame(mc, start, log, teletext), (video.W, 0))
                path = f"{out}_{mc.frames}.png"
                pygame.image.save(pygame.transform.scale(both, (4 * video.W, 2 * video.H)), path)
                print(f"frame {mc.frames}: {path}")
            if mc.frames == max(frames):
                raise SystemExit(0)
        return surf

    video.render = render
    sys.argv = ["equiv_trace.py", f"--tree={ROOT}", f"--out={out}.trace", "--session=random",
                f"--track={opts.get('track', 'Silverstone')}", f"--seed={opts.get('seed', '1')}",
                f"--frames={max(frames) + 1}"]
    runpy.run_path(str(ROOT / "tools" / "equiv_trace.py"), run_name="__main__")


if __name__ == "__main__":
    main()
