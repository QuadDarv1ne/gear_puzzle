# -*- coding: utf-8 -*-
"""Прекомпилированная графика: шестерёнки, тени, фон, кнопки, звёзды."""

import math

import pygame

from .config import (BG_BOT, BG_TOP, BTN, BTN_H, CELL_LN, GEAR_R, GLOW, HOLE,
                     SCREW, STEEL_D, STEEL_O, STEEL_STYLE, SUB, TEXT, W, H,
                     GOLD_STYLE)
from .utils import pol


def draw_star(s, center, r, color):
    cx, cy = center
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.45
        pts.append(pol(cx, cy, rr, -math.pi / 2 + i * math.pi / 5))
    pygame.draw.polygon(s, color, pts)


def make_gear(radius, style, teeth=None, tooth_h=0.20):
    """Нарисовать шестерёнку в поверхность (повороты делаются позже)."""
    if teeth is None:
        teeth = max(10, min(20, int(radius / 3.4)))
    tooth = radius * tooth_h
    r_out = radius + tooth
    s = int(r_out * 2 + 14)
    surf = pygame.Surface((s, s), pygame.SRCALPHA)
    c = s / 2.0
    step = 2 * math.pi / teeth
    pts = []
    for i in range(teeth):
        b = i * step
        pts.append(pol(c, c, radius * 0.97, b))
        pts.append(pol(c, c, r_out, b + step * 0.25))
        pts.append(pol(c, c, r_out, b + step * 0.53))
        pts.append(pol(c, c, radius * 0.97, b + step * 0.78))
    pygame.draw.circle(surf, style["body"], (int(c), int(c)), int(radius))
    pygame.draw.polygon(surf, style["body"], pts)
    pygame.draw.polygon(surf, style["outline"], pts, 3)
    pygame.draw.circle(surf, style["outline"], (int(c), int(c)), int(radius), 2)
    # внутренний диск с ободом
    pygame.draw.circle(surf, style["dark"], (int(c), int(c)), int(radius * 0.60))
    pygame.draw.circle(surf, style["body"], (int(c), int(c)), int(radius * 0.52))
    # отверстия или винты
    if style.get("holes") == "spokes":
        for i in range(4):
            a = math.pi / 4 + i * math.pi / 2
            hx, hy = pol(c, c, radius * 0.34, a)
            hr = max(3, int(radius * 0.13))
            pygame.draw.circle(surf, HOLE, (int(hx), int(hy)), hr)
            pygame.draw.circle(surf, style["outline"], (int(hx), int(hy)), hr, 2)
    else:
        for i in range(6):
            a = i * math.pi / 3 + 0.26
            hx, hy = pol(c, c, radius * 0.36, a)
            sr = max(3, int(radius * 0.10))
            pygame.draw.circle(surf, SCREW, (int(hx), int(hy)), sr)
            pygame.draw.circle(surf, STEEL_O, (int(hx), int(hy)), sr, 1)
            sa = a + 0.7
            x1, y1 = pol(hx, hy, sr * 0.8, sa)
            x2, y2 = pol(hx, hy, sr * 0.8, sa + math.pi)
            pygame.draw.line(surf, (40, 46, 54), (int(x1), int(y1)), (int(x2), int(y2)), 2)
    # ступица
    if style.get("center") == "nut":
        side = radius * 0.34
        rect = pygame.Rect(0, 0, int(side), int(side))
        rect.center = (int(c), int(c))
        pygame.draw.rect(surf, style["dark"], rect, border_radius=4)
        pygame.draw.rect(surf, style["outline"], rect, 2, border_radius=4)
        pygame.draw.circle(surf, SCREW, (int(c), int(c)), max(3, int(radius * 0.07)))
    else:
        pygame.draw.circle(surf, style["dark"], (int(c), int(c)), int(radius * 0.16))
        pygame.draw.circle(surf, style["outline"], (int(c), int(c)), int(radius * 0.16), 2)
        pygame.draw.circle(surf, HOLE, (int(c), int(c)), max(2, int(radius * 0.075)))
    if style.get("mark"):
        pygame.draw.circle(surf, style["mark"], (int(c), int(c)), max(3, int(radius * 0.10)))
    # блик
    hb = pygame.Rect(0, 0, int(r_out * 2) - 10, int(r_out * 2) - 10)
    hb.center = (int(c), int(c))
    pygame.draw.arc(surf, style["light"], hb, math.radians(115), math.radians(175), 3)
    return surf


def make_shadow(radius):
    s = pygame.Surface((radius * 2 + 8, radius * 2 + 8), pygame.SRCALPHA)
    pygame.draw.circle(s, (0, 0, 0), (s.get_width() // 2, s.get_height() // 2), radius)
    return s


def make_ghost():
    """Пунктирный контур шестерёнки — "здесь она должна стоять в итоге"."""
    s = pygame.Surface(((GEAR_R + 10) * 2,) * 2, pygame.SRCALPHA)
    w = s.get_width()
    rect = (10, 10, w - 20, w - 20)
    for i in range(12):
        a0 = i * math.pi / 6
        pygame.draw.arc(s, SUB, rect, a0, a0 + math.pi / 9, 2)
    pygame.draw.circle(s, SUB, (w // 2, w // 2), 3)
    s.set_alpha(85)
    return s


def make_background():
    surf = pygame.Surface((W, H))
    for y in range(H):
        t = y / H
        col = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3))
        pygame.draw.line(surf, col, (0, y), (W, y))
    for img, pos, alpha in (
        (make_gear(150, GOLD_STYLE, 18), (120, H - 140), 22),
        (make_gear(120, STEEL_STYLE, 14), (W - 80, H - 70), 18),
        (make_gear(95, STEEL_STYLE, 12), (60, 170), 16),
    ):
        img.set_alpha(alpha)
        surf.blit(img, img.get_rect(center=pos))
    return surf


def load_font(size, bold=False):
    for name in ("arial", "dejavusans", "liberationsans", "notosans", "freesans"):
        if name in pygame.font.get_fonts():
            return pygame.font.SysFont(name, size, bold=bold)
    return pygame.font.Font(None, size)


def _ellipsize(text, size, max_w, fonts_fn):
    """Обрезать текст с "…", если он шире max_w (fonts_fn — рендер строки)."""
    if max_w <= 0:
        return ""
    if fonts_fn(size, text).get_width() <= max_w:
        return text
    while text:
        if fonts_fn(size, text + "…").get_width() <= max_w:
            return text + "…"
        text = text[:-1].rstrip()
    return ""


class Button:
    def __init__(self, rect, label, action, size=20, disabled=False):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.action = action
        self.size = size
        self.disabled = disabled      # неактивная кнопка — серая, без ховера

    def hit(self, pos):
        return self.rect.collidepoint(pos)

    def draw(self, s, mouse, fonts):
        hov = self.rect.collidepoint(mouse) and not self.disabled
        body = (36, 42, 54) if self.disabled else (BTN_H if hov else BTN)
        pygame.draw.rect(s, body, self.rect, border_radius=10)
        pygame.draw.rect(s, STEEL_D if hov else CELL_LN, self.rect, 2,
                         border_radius=10)
        label = _ellipsize(self.label, self.size, self.rect.width - 16, fonts)
        col = GLOW if hov else (SUB if self.disabled else TEXT)
        img = fonts(self.size, label, col, hov)
        s.blit(img, img.get_rect(center=self.rect.center))
