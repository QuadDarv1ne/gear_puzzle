# -*- coding: utf-8 -*-
"""Прекомпилированная графика: шестерёнки, тени, фон, свечения, кнопки.

Все спрайты рисуются с суперсэмплингом (SSAA) и уменьшаются сглаживанием —
это даёт гладкие края без дорогой отрисовки каждого кадра.
"""

import math

import pygame

from .config import (BG_BOT, BG_TOP, BTN, BTN_H, CELL_LN, GEAR_R, GLOW,
                     GOLD_STYLE, HOLE, SCREW, STEEL_D, STEEL_O, STEEL_STYLE,
                     SUB, TEXT, W, H)
from .utils import pol

# сглаженные звёзды кэшируются по (радиус, цвет)
_STAR_CACHE = {}


def draw_star(s, center, r, color):
    key = (int(r), color)
    img = _STAR_CACHE.get(key)
    if img is None:
        ss = 4
        size = int(r * 2 * ss) + 8
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size / 2.0
        pts = []
        for i in range(10):
            rr = (r * ss) if i % 2 == 0 else (r * ss * 0.45)
            pts.append(pol(c, c, rr, -math.pi / 2 + i * math.pi / 5))
        pygame.draw.polygon(surf, color, pts)
        img = pygame.transform.smoothscale(surf, (size // ss, size // ss))
        _STAR_CACHE[key] = img
    s.blit(img, img.get_rect(center=(int(center[0]), int(center[1]))))


def make_gear(radius, style, teeth=None, tooth_h=0.20):
    """Нарисовать шестерёнку в поверхность (повороты делаются позже).

    Рисуется в 4× разрешении и уменьшается сглаживанием: зубья, отверстия
    и контуры получаются гладкими. Добавлены объёмные тени у обода и блик.
    """
    ss = 4
    if teeth is None:
        teeth = max(10, min(20, int(radius / 3.4)))
    R = radius * ss
    tooth = R * tooth_h
    r_out = R + tooth
    size = int(r_out * 2 + 14 * ss)
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size / 2.0
    step = 2 * math.pi / teeth
    pts = []
    for i in range(teeth):
        b = i * step
        pts.append(pol(c, c, R * 0.97, b))
        pts.append(pol(c, c, r_out, b + step * 0.25))
        pts.append(pol(c, c, r_out, b + step * 0.53))
        pts.append(pol(c, c, R * 0.97, b + step * 0.78))
    pygame.draw.circle(surf, style["body"], (int(c), int(c)), int(R))
    pygame.draw.polygon(surf, style["body"], pts)

    # объём: затемнение к ободу кольцами + мягкий блик сверху слева
    for i in range(6):
        rr = int(R * (0.58 + 0.42 * (i + 1) / 6))
        a = int(10 + i * 4)
        pygame.draw.circle(surf, (*style["dark"], a), (int(c), int(c)), rr,
                           max(1, int(R * 0.07)))
    light = pygame.Surface((size, size), pygame.SRCALPHA)
    pygame.draw.circle(light, (*style["light"], 26),
                       (int(c - R * 0.26), int(c - R * 0.30)), int(R * 0.52))
    pygame.draw.circle(light, (*style["light"], 34),
                       (int(c - R * 0.24), int(c - R * 0.28)), int(R * 0.20))
    surf.blit(light, (0, 0))

    pygame.draw.polygon(surf, style["outline"], pts, 3 * ss)
    pygame.draw.circle(surf, style["outline"], (int(c), int(c)), int(R), 2 * ss)
    # внутренний диск с ободом
    pygame.draw.circle(surf, style["dark"], (int(c), int(c)), int(R * 0.60))
    pygame.draw.circle(surf, style["body"], (int(c), int(c)), int(R * 0.52))
    # отверстия или винты
    if style.get("holes") == "spokes":
        for i in range(4):
            a = math.pi / 4 + i * math.pi / 2
            hx, hy = pol(c, c, R * 0.34, a)
            hr = max(3 * ss, int(R * 0.13))
            pygame.draw.circle(surf, HOLE, (int(hx), int(hy)), hr)
            pygame.draw.circle(surf, style["outline"], (int(hx), int(hy)), hr, 2 * ss)
    else:
        for i in range(6):
            a = i * math.pi / 3 + 0.26
            hx, hy = pol(c, c, R * 0.36, a)
            sr = max(3 * ss, int(R * 0.10))
            pygame.draw.circle(surf, SCREW, (int(hx), int(hy)), sr)
            pygame.draw.circle(surf, STEEL_O, (int(hx), int(hy)), sr, ss)
            sa = a + 0.7
            x1, y1 = pol(hx, hy, sr * 0.8, sa)
            x2, y2 = pol(hx, hy, sr * 0.8, sa + math.pi)
            pygame.draw.line(surf, (40, 46, 54), (int(x1), int(y1)),
                             (int(x2), int(y2)), 2 * ss)
    # ступица
    if style.get("center") == "nut":
        side = R * 0.34
        rect = pygame.Rect(0, 0, int(side), int(side))
        rect.center = (int(c), int(c))
        pygame.draw.rect(surf, style["dark"], rect, border_radius=4 * ss)
        pygame.draw.rect(surf, style["outline"], rect, 2 * ss, border_radius=4 * ss)
        pygame.draw.circle(surf, SCREW, (int(c), int(c)), max(3 * ss, int(R * 0.07)))
    else:
        pygame.draw.circle(surf, style["dark"], (int(c), int(c)), int(R * 0.16))
        pygame.draw.circle(surf, style["outline"], (int(c), int(c)), int(R * 0.16),
                           2 * ss)
        pygame.draw.circle(surf, HOLE, (int(c), int(c)), max(2 * ss, int(R * 0.075)))
    if style.get("mark"):
        pygame.draw.circle(surf, style["mark"], (int(c), int(c)),
                           max(3 * ss, int(R * 0.10)))
    # блик-дуга
    hb = pygame.Rect(0, 0, int(r_out * 2) - 10 * ss, int(r_out * 2) - 10 * ss)
    hb.center = (int(c), int(c))
    pygame.draw.arc(surf, style["light"], hb, math.radians(112), math.radians(172),
                    3 * ss)
    return pygame.transform.smoothscale(surf, (size // ss, size // ss))


def make_shadow(radius):
    """Мягкая тень с плавным затуханием к краям."""
    ss = 3
    R = radius * ss
    size = R * 2 + 8 * ss
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    steps = 12
    for i in range(steps, 0, -1):
        t = i / steps
        a = int(6 + 6 * (1 - t) ** 2)
        pygame.draw.circle(surf, (0, 0, 0, a), (c, c), int(R * (0.72 + 0.28 * t)))
    return pygame.transform.smoothscale(surf, (size // ss, size // ss))


def make_ghost():
    """Пунктирный контур шестерёнки — "здесь она должна стоять в итоге"."""
    ss = 3
    R = GEAR_R + 10
    size = R * 2 * ss
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    rect = (10 * ss, 10 * ss, size - 20 * ss, size - 20 * ss)
    for i in range(12):
        a0 = i * math.pi / 6
        pygame.draw.arc(s, SUB, rect, a0, a0 + math.pi / 9, 2 * ss)
    pygame.draw.circle(s, SUB, (size // 2, size // 2), 3 * ss)
    out = pygame.transform.smoothscale(s, (R * 2, R * 2))
    out.set_alpha(85)
    return out


def make_glow(radius, color, peak=120):
    """Мягкое радиальное свечение (лампа, ореол)."""
    ss = 2
    R = radius * ss
    size = R * 2
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    steps = max(8, radius // 2)
    for i in range(steps, 0, -1):
        t = i / steps
        a = int(peak * (1 - t) ** 2.4)
        if a <= 0:
            continue
        pygame.draw.circle(s, (*color, a), (c, c), int(R * t))
    return pygame.transform.smoothscale(s, (size // ss, size // ss))


def make_ring_glow(radius, color=GLOW):
    """Мягкое кольцо вокруг шестерёнки работающей цепи."""
    ss = 3
    pad = 12
    size = (radius + pad) * 2 * ss
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    for i in range(6):
        a = max(6, 110 - i * 20)
        w = (4 + i * 3) * ss
        pygame.draw.circle(s, (*color, a), (c, c), radius * ss, w)
    return pygame.transform.smoothscale(s, (size // ss, size // ss))


def make_background():
    surf = pygame.Surface((W, H))
    for y in range(H):
        t = y / H
        col = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3))
        pygame.draw.line(surf, col, (0, y), (W, y))
    # декоративные шестерёнки с мягким ореолом
    for img, pos, alpha, glow_col in (
        (make_gear(150, GOLD_STYLE, 18), (120, H - 140), 22, (225, 164, 61)),
        (make_gear(120, STEEL_STYLE, 14), (W - 80, H - 70), 18, (146, 155, 166)),
        (make_gear(95, STEEL_STYLE, 12), (60, 170), 16, (146, 155, 166)),
    ):
        g = make_glow(int(img.get_width() * 0.42), glow_col, peak=60)
        g.set_alpha(alpha + 14)
        surf.blit(g, g.get_rect(center=pos))
        img.set_alpha(alpha)
        surf.blit(img, img.get_rect(center=pos))
    # виньетка: затемнение к углам, фокус на доске
    small = pygame.Surface((W // 8, H // 8), pygame.SRCALPHA)
    cx, cy = W // 16, H // 16
    maxd = math.hypot(cx, cy)
    for y in range(H // 8):
        for x in range(W // 8):
            d = math.hypot(x - cx, y - cy) / maxd
            a = int(max(0.0, d - 0.5) * 190)
            if a:
                small.set_at((x, y), (0, 0, 0, a))
    surf.blit(pygame.transform.smoothscale(small, (W, H)), (0, 0))
    return surf


def load_font(size, bold=False):
    for name in ("arial", "dejavusans", "liberationsans", "notosans", "freesans"):
        if name in pygame.font.get_fonts():
            return pygame.font.SysFont(name, size, bold=bold)
    return pygame.font.Font(None, size)


def _ellipsize(text, size, max_w, fonts_fn):
    """Обрезать текст с "…", если он шире max_w (fonts_fn — рендер строки).

    Бинарный поиск по длине вместо посимвольного: длинные строки из
    повреждённого файла рекордов не тормозят отрисовку.
    """
    if max_w <= 0:
        return ""
    if fonts_fn(size, text).get_width() <= max_w:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if fonts_fn(size, text[:mid].rstrip() + "…").get_width() <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return (text[:lo].rstrip() + "…") if lo else ""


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
        # мягкая тень под кнопкой — «приподнятый» вид
        pygame.draw.rect(s, (12, 16, 22), self.rect.move(0, 3),
                         border_radius=10)
        body = (36, 42, 54) if self.disabled else (BTN_H if hov else BTN)
        pygame.draw.rect(s, body, self.rect, border_radius=10)
        pygame.draw.rect(s, STEEL_D if hov else CELL_LN, self.rect, 2,
                         border_radius=10)
        label = _ellipsize(self.label, self.size, self.rect.width - 16, fonts)
        col = GLOW if hov else (SUB if self.disabled else TEXT)
        img = fonts(self.size, label, col, hov)
        s.blit(img, img.get_rect(center=self.rect.center))
