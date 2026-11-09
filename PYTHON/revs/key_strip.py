"""
Function Key Label Strip for Acornsoft REVS (1985 BBC Model B Edition).
Emulates the BBC Micro red function key template strip with full mouse clickability.
"""

from __future__ import annotations
from typing import Dict, List, Optional, Tuple
import pygame


class FunctionKeyStrip:
    STRIP_HEIGHT = 64
    NUM_BUTTONS = 12

    def __init__(self) -> None:
        self.f_key_font: Optional[pygame.font.Font] = None
        self.label_font: Optional[pygame.font.Font] = None
        self._cache: Dict[Tuple[str, Tuple[int, int, int]], pygame.Surface] = {}
        self._init_fonts()

    def _init_fonts(self) -> None:
        if not pygame.font.get_init():
            try:
                pygame.font.init()
            except Exception:
                return
        sysfonts = ["menlo", "monaco", "sfnsmono", "consolas", "courier", "dejavusansmono", "monospace"]
        try:
            self.f_key_font = pygame.font.SysFont(sysfonts, 12, bold=True)
            self.label_font = pygame.font.SysFont(sysfonts, 11, bold=False)
        except Exception:
            try:
                self.f_key_font = pygame.font.Font(None, 16)
                self.label_font = pygame.font.Font(None, 15)
            except Exception:
                self.f_key_font = None
                self.label_font = None

    def _render_text(self, text: str, font: Optional[pygame.font.Font], color: Tuple[int, int, int]) -> Optional[pygame.Surface]:
        if font is None or not text:
            return None
        key = (text, color)
        surf = self._cache.get(key)
        if surf is None:
            try:
                surf = font.render(text, True, color)
                self._cache[key] = surf
            except Exception:
                return None
        return surf

    def get_button_specs(
        self,
        assisted_steering: bool,
        show_minimap: bool,
        authentic_fps: bool,
        hires_mode: bool,
    ) -> List[Tuple[str, str, List[str]]]:
        assist_lbl = "ON" if assisted_steering else "OFF"
        map_lbl = "ON" if show_minimap else "OFF"
        fps_lbl = "15 FPS" if authentic_fps else "60 FPS"
        gfx_lbl = "BBC Mode" if hires_mode else "Hi-Res"

        return [
            ("F1",  "P", ["Main Menu", "/ Pits"]),
            ("F2",  "",  ["Practice", "Session"]),
            ("F3",  "",  ["Qualify", "Session"]),
            ("F4",  "",  ["Start", "Race"]),
            ("F5",  "W", ["Wing", "Setup"]),
            ("F6",  "",  ["Steer Ast", assist_lbl]),
            ("F7",  "M", ["Track Map", map_lbl]),
            ("F8",  "L", ["Lap Times", "/ Grid"]),
            ("F9",  "R", ["Restart", "Session"]),
            ("F10", "",  ["6502 &", "Track Lab"]),
            ("F11", "",  ["Timing", fps_lbl]),
            ("F12", "",  ["Display", gfx_lbl]),
        ]

    def get_active_button_idx(self, screen_mode: str, session_mode: str) -> Optional[int]:
        if screen_mode == "MENU":
            return 0
        if screen_mode == "WINGS":
            return 4
        if screen_mode == "STANDINGS":
            return 7
        if screen_mode == "LAB":
            return 9
        if screen_mode == "DRIVING":
            if session_mode == "PRACTICE":
                return 1
            if session_mode == "QUALIFYING":
                return 2
            if session_mode in ("GRID_COUNTDOWN", "RACE", "FINISHED"):
                return 3
        return None

    def get_button_at(self, x: float, y: float, rect: pygame.Rect) -> Optional[int]:
        if not rect.collidepoint(x, y):
            return None
        rel_x = x - rect.x
        btn_w = rect.width / self.NUM_BUTTONS
        idx = int(rel_x // btn_w)
        if 0 <= idx < self.NUM_BUTTONS:
            return idx
        return None

    def render(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        screen_mode: str,
        session_mode: str,
        assisted_steering: bool,
        show_minimap: bool,
        authentic_fps: bool,
        hires_mode: bool,
        hover_idx: Optional[int] = None,
    ) -> None:
        pygame.draw.rect(surface, (16, 17, 22), rect)
        pygame.draw.line(surface, (70, 75, 95), (rect.x, rect.y), (rect.right, rect.y), 1)

        specs = self.get_button_specs(assisted_steering, show_minimap, authentic_fps, hires_mode)
        active_idx = self.get_active_button_idx(screen_mode, session_mode)
        btn_w = rect.width / self.NUM_BUTTONS

        for i, (f_k, n_k, lines) in enumerate(specs):
            bx = int(rect.x + i * btn_w)
            bw = int(rect.x + (i + 1) * btn_w) - bx
            btn_r = pygame.Rect(bx + 1, rect.y + 3, bw - 2, rect.height - 6)

            is_active = (i == active_idx)
            is_hover = (i == hover_idx)

            if is_active:
                bg_col = (38, 34, 48)
                border_col = (245, 200, 55)
            elif is_hover:
                bg_col = (28, 30, 42)
                border_col = (130, 140, 170)
            else:
                bg_col = (21, 22, 29)
                border_col = (46, 49, 62)

            pygame.draw.rect(surface, bg_col, btn_r, border_radius=3)
            pygame.draw.rect(surface, border_col, btn_r, width=1, border_radius=3)

            f_col = (215, 75, 75) if f_k.startswith("F") else (110, 130, 170)
            f_surf = self._render_text(f_k, self.f_key_font, f_col)
            if f_surf:
                surface.blit(f_surf, (btn_r.x + 5, btn_r.y + 4))

            if n_k:
                sep_surf = self._render_text("/", self.f_key_font, (80, 85, 105))
                n_col = (255, 235, 100) if is_active else (230, 230, 240)
                n_surf = self._render_text(n_k, self.f_key_font, n_col)
                if sep_surf and f_surf:
                    surface.blit(sep_surf, (btn_r.x + 5 + f_surf.get_width() + 2, btn_r.y + 4))
                if n_surf and sep_surf and f_surf:
                    surface.blit(n_surf, (btn_r.x + 5 + f_surf.get_width() + sep_surf.get_width() + 4, btn_r.y + 4))

            lbl_col = (255, 235, 120) if is_active else ((255, 255, 255) if is_hover else (220, 220, 230))
            line_surfs = [self._render_text(line, self.label_font, lbl_col) for line in lines]
            valid_surfs = [s for s in line_surfs if s is not None]

            if valid_surfs:
                line_spacing = 13
                total_h = len(valid_surfs) * line_spacing
                start_y = btn_r.y + 20 + ((btn_r.height - 20) - total_h) // 2
                for j, s in enumerate(valid_surfs):
                    lx = btn_r.x + (btn_r.width - s.get_width()) // 2
                    surface.blit(s, (lx, start_y + j * line_spacing))
