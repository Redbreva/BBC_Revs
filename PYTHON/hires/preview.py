"""
A look-and-listen preview of the Hi-Res dashboard artwork and engine sound,
for approving them before the Hi-Res mode itself is built.

    ../.venv/bin/python hires/preview.py

    Up arrow (or W, or R2)        throttle
    Down arrow (or S, or L2)      brake
    Left / Right (or left stick)  turn the steering wheel
    Q / TAB (or R1 / L1)          gear up / gear down
    T (or Triangle)               start or stop the engine
    B                             switch between the Hi-Res art and a flat backdrop
    M                             mute
    Esc                           quit

THIS IS NOT THE GAME. The revs here come from a toy model (an engine with
some inertia, tied to a made-up road speed when in gear) that exists only so
the needle and the sound have something to follow. In the real Hi-Res mode
the needle, gear, steering and sound will be driven by the converted game's
own variables, as recorded in hires/assets/layout.json.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pygame

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from engine_sound import EngineSound  # noqa: E402

ASSETS = HERE / "assets"
WIN_W = 1280
GEARS = ["R", "N", "1", "2", "3", "4", "5"]
RATIO = {"R": 3.2, "1": 3.0, "2": 2.1, "3": 1.6, "4": 1.3, "5": 1.1}    # toy ratios
IDLE, LIMIT = 1100.0, 9600.0


def rev_count(rpm: float) -> float:
    """The game's revCount for an engine speed (16.89 per 1000 rpm)."""
    return rpm * 16.89 / 1000.0


def needle_angle(revs: float) -> float:
    """The original's needle position: 152 steps to the turn, 6 at the top."""
    return ((max(revs, 30.0) * 0.75 - 76.0) % 152.0) * 2.0 * math.pi / 152.0


def main():
    pygame.mixer.pre_init(22050, -16, 1, 512)
    pygame.init()
    layout = json.loads((ASSETS / "layout.json").read_text())
    full = pygame.image.load(str(ASSETS / "dash_base.png"))
    k = WIN_W / full.get_width()                    # window pixels per image pixel
    unit = layout["scale"] * k                      # window pixels per view unit
    win = (WIN_W, round(full.get_height() * k))
    screen = pygame.display.set_mode(win)
    pygame.display.set_caption("Revs Hi-Res preview: dashboard artwork and engine sound (not the game)")

    def load(name):
        img = pygame.image.load(str(ASSETS / name)).convert_alpha()
        return pygame.transform.smoothscale(img, (round(img.get_width() * k), round(img.get_height() * k)))

    base, glass, wheel = load("dash_base.png"), load("dash_glass.png"), load("wheel.png")
    gear_font = pygame.font.Font(pygame.font.match_font("dinalternate", bold=True)
                                 or pygame.font.match_font("helveticaneue", bold=True),
                                 round(layout["gear_number"]["height"] * unit))
    hud = pygame.font.Font(pygame.font.match_font("helveticaneue"), 15)
    engine = EngineSound()
    try:
        from revs.pad import Pad
        pad = Pad()
    except Exception:
        pad = None

    clock = pygame.time.Clock()
    rpm, speed, steer, gear = 0.0, 0.0, 0.0, 1          # gear index into GEARS
    running, art, muted = False, True, False
    road = 0.0
    while True:
        dt = clock.tick(50) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                engine.stop()
                return
            if pad:
                pad.handle_event(e)
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_q:
                    gear = min(len(GEARS) - 1, gear + 1)
                elif e.key == pygame.K_TAB:
                    gear = max(0, gear - 1)
                elif e.key == pygame.K_t:
                    running = not running
                elif e.key == pygame.K_b:
                    art = not art
                elif e.key == pygame.K_m:
                    muted = not muted
            elif e.type == pygame.CONTROLLERBUTTONDOWN:
                if e.button == pygame.CONTROLLER_BUTTON_RIGHTSHOULDER:
                    gear = min(len(GEARS) - 1, gear + 1)
                elif e.button == pygame.CONTROLLER_BUTTON_LEFTSHOULDER:
                    gear = max(0, gear - 1)
                elif e.button == pygame.CONTROLLER_BUTTON_Y:
                    running = not running

        keys = pygame.key.get_pressed()
        throttle = 1.0 if keys[pygame.K_UP] or keys[pygame.K_w] else 0.0
        brake = 1.0 if keys[pygame.K_DOWN] or keys[pygame.K_s] else 0.0
        turn = (keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]) * 1.0
        p = pad.read() if pad else {}
        if p:
            throttle = max(throttle, p["throttle"])
            brake = max(brake, p["brake"])
            if abs(p["steer"]) > 0.06:
                turn = p["steer"]

        # --- the toy model (see the note at the top) ---
        name = GEARS[gear]
        if not running:
            rpm = max(0.0, rpm - 4000.0 * dt)
        elif name == "N":
            target = IDLE + throttle * (LIMIT - IDLE)
            rpm += (target - rpm) * min(1.0, (6.0 if throttle else 2.2) * dt)
        else:
            pull = throttle * 46.0 * (1.0 - (rpm / LIMIT) ** 3) / RATIO[name] * 3.0
            drag = 2.0 + speed * 0.045 + brake * 70.0
            speed = max(0.0, speed + (pull - drag) * dt)
            rpm = max(IDLE * 0.9, speed * RATIO[name] * 34.0)
            if rpm > LIMIT:
                rpm = LIMIT - 250.0 * (pygame.time.get_ticks() // 40 % 2)   # on the limiter
                speed = rpm / (RATIO[name] * 34.0)
        if name == "N":
            speed = max(0.0, speed - (4.0 + brake * 70.0) * dt)
        target_steer = turn * 95.0
        steer += (target_steer - steer) * min(1.0, 7.0 * dt)
        road = (road + speed * dt * 0.25) % 1.0
        engine.update(rpm if not muted else 0.0, throttle if running else 0.0)

        # --- draw ---
        horizon = round(96 * unit)
        screen.fill((104, 158, 224))
        pygame.draw.rect(screen, (62, 132, 58), (0, horizon, win[0], win[1] - horizon))
        cx = win[0] / 2 - steer * 1.6
        pygame.draw.polygon(screen, (64, 64, 68), [(cx - 10, horizon), (cx + 10, horizon),
                                                   (win[0] / 2 + 620, win[1]), (win[0] / 2 - 620, win[1])])
        for i in range(8):                               # centre line dashes rushing past
            z0 = ((i + road) / 8.0) ** 2.6
            z1 = ((i + road + 0.45) / 8.0) ** 2.6
            y0, y1 = horizon + (win[1] - horizon) * z0, horizon + (win[1] - horizon) * min(1.0, z1)
            x0 = cx + (win[0] / 2 - cx) * z0
            x1 = cx + (win[0] / 2 - cx) * min(1.0, z1)
            pygame.draw.polygon(screen, (232, 232, 224), [(x0 - 1 - 9 * z0, y0), (x0 + 1 + 9 * z0, y0),
                                                          (x1 + 1 + 9 * z1, y1), (x1 - 1 - 9 * z1, y1)])
        if art:
            screen.blit(base, (0, 0))
            a = needle_angle(rev_count(rpm))
            px_, py_ = (v * unit for v in layout["rev_needle"]["pivot"])
            length = layout["rev_needle"]["length"] * unit
            sx, sy = math.sin(a), -math.cos(a)
            tip = (px_ + length * sx, py_ + length * sy)
            tail = (px_ - length * 0.22 * sx, py_ - length * 0.22 * sy)
            w = max(2, round(0.9 * unit))
            pygame.draw.line(screen, (0, 0, 0), (tail[0] + 2, tail[1] + 3), (tip[0] + 2, tip[1] + 3), w)
            pygame.draw.line(screen, (242, 100, 24), tail, tip, w)
            screen.blit(glass, (0, 0))
            g = gear_font.render(name, True, (22, 22, 24))
            gx, gy = (v * unit for v in layout["gear_number"]["centre"])
            screen.blit(g, (gx - g.get_width() / 2, gy - g.get_height() / 2))
            turned = pygame.transform.rotozoom(wheel, -steer, 1.0)
            wx, wy = (v * unit for v in layout["wheel"]["centre"])
            screen.blit(turned, (wx - turned.get_width() / 2, wy - turned.get_height() / 2))
        text = (f"{'ENGINE RUNNING' if running else 'ENGINE OFF - press T'}    {rpm:5.0f} rpm    gear {name}"
                f"    throttle {throttle * 100:3.0f}%{'    MUTED' if muted else ''}"
                "        preview only: toy rev model, not the game")
        label = hud.render(text, True, (255, 255, 255))
        pygame.draw.rect(screen, (0, 0, 0), (0, 0, win[0], 24))
        screen.blit(label, (10, 3))
        pygame.display.flip()
        if "--frames" in sys.argv and pygame.time.get_ticks() > 1000 * int(sys.argv[sys.argv.index("--frames") + 1]) / 50:
            if "--shot" in sys.argv:
                pygame.image.save(screen, sys.argv[sys.argv.index("--shot") + 1])
            engine.stop()
            return


if __name__ == "__main__":
    main()
