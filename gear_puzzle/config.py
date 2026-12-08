# -*- coding: utf-8 -*-
"""Константы, настройки и палитра игры "Шестерёнки"."""

import math
import os

import pygame

# ------------------------------------------------------------------ настройка
FPS = 60
W, H = 1180, 860
HUD_H = 64
CELL = 108
PANEL_W = 300
GEAR_R = 45        # радиус шестерёнки на доске
GEAR_TOOTH = 9     # высота зуба
GEAR_TEETH = 12    # число зубьев
ROLL_DEG = 360.0 * CELL / (2 * math.pi * GEAR_R)   # перекат шестерёнки за ход
STAR_PAR = {"easy": (28, 45), "normal": (55, 85), "hard": (80, 120)}

# файл рекордов/настроек лежит рядом с точкой входа (на уровень выше пакета)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDS_PATH = os.path.join(BASE_DIR, "gear_puzzle_records.json")

DIFFS = {
    "easy":   dict(label="4×4 · лёгкая",  n=4, fixed=1, spare=1, moves=120),
    "normal": dict(label="5×5 · средняя", n=5, fixed=2, spare=2, moves=220),
    "hard":   dict(label="6×6 · сложная", n=6, fixed=3, spare=1, moves=320),
}

# кампания: 12 детерминированных "машин" с нарастающей сложностью
CAMPAIGN_LEVELS = [
    dict(name="Вентилятор",     n=4, fixed=1, spare=1, moves=120),
    dict(name="Кофемолка",      n=4, fixed=1, spare=2, moves=140),
    dict(name="Насос",          n=4, fixed=2, spare=1, moves=160),
    dict(name="Лебёдка",        n=4, fixed=2, spare=2, moves=180),
    dict(name="Лифт",           n=5, fixed=2, spare=1, moves=200),
    dict(name="Конвейер",       n=5, fixed=2, spare=2, moves=220),
    dict(name="Кран",           n=5, fixed=3, spare=1, moves=240),
    dict(name="Компрессор",     n=5, fixed=3, spare=2, moves=260),
    dict(name="Турбина",        n=6, fixed=2, spare=2, moves=280),
    dict(name="Пресс",          n=6, fixed=3, spare=2, moves=300),
    dict(name="Часы",           n=6, fixed=3, spare=3, moves=320),
    dict(name="Сердце машины",  n=6, fixed=4, spare=3, moves=360),
]
SIZE_KEY = {4: "easy", 5: "normal", 6: "hard"}

SCORE_BASE = {"easy": 100, "normal": 200, "hard": 300, "daily": 300}

# ---------------------------------------------------------------- управление
# Действие -> (код клавиши pygame по умолчанию, юникод русской раскладки).
# Юникод нужен, чтобы действие срабатывало и в русской раскладке (как было:
# Z/Я, H/Р, G/П, M/Ь, R/К, N/Т, C/С). Пользовательские привязки из настроек
# перекрывают дефолты и хранятся в gear_puzzle_records.json.
KEYBIND_DEFS = {
    "undo":     (pygame.K_z, "я"),
    "hint":     (pygame.K_h, "р"),
    "ghost":    (pygame.K_g, "п"),
    "sound":    (pygame.K_m, "ь"),
    "restart":  (pygame.K_r, "к"),
    "new":      (pygame.K_n, "т"),
    "continue": (pygame.K_c, "с"),
}
# подписи действий для экрана настроек (в порядке отображения)
KEYBIND_LABELS = [
    ("undo",     "Отмена хода"),
    ("hint",     "Подсказка"),
    ("ghost",    "Призрачная цель"),
    ("sound",    "Звук вкл/выкл"),
    ("restart",  "Заново"),
    ("new",      "Новая партия"),
    ("continue", "Продолжить партию"),
]

# клавиши, которые нельзя назначить на действие: они всегда обрабатываются
# как фиксированные (навигация доски/меню, полный экран) и перехватываются
# раньше проверки привязок — мёртвая привязка работала бы как запрет
FIXED_KEYS = frozenset((
    pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN,
    pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
    pygame.K_ESCAPE, pygame.K_F11, pygame.K_f, pygame.K_DELETE,
))


# --------------------------------------------------------------------- палитра
BG_TOP, BG_BOT = (30, 36, 46), (15, 19, 26)
PLATE, PLATE_D = (43, 50, 65), (26, 31, 41)
CELL_BG, CELL_LN = (22, 27, 36), (60, 70, 88)
HOLE, HOLE_IN = (11, 14, 19), (18, 22, 30)
GOLD, GOLD_D, GOLD_L, GOLD_O = (225, 164, 61), (150, 101, 30), (246, 205, 112), (94, 64, 17)
STEEL, STEEL_D, STEEL_L, STEEL_O = (146, 155, 166), (94, 102, 112), (184, 192, 202), (58, 64, 72)
SCREW = (66, 73, 82)
TEXT, SUB = (233, 230, 220), (152, 161, 174)
RED, GREEN = (226, 90, 76), (96, 205, 100)
BTN, BTN_H = (56, 66, 84), (78, 90, 112)
GLOW = (255, 216, 130)

PASSABLE = ("gear", "fixed", "driver", "target")

GOLD_STYLE   = dict(body=GOLD, dark=GOLD_D, light=GOLD_L, outline=GOLD_O, holes="spokes")
STEEL_STYLE  = dict(body=STEEL, dark=STEEL_D, light=STEEL_L, outline=STEEL_O, holes="screws")
DRIVER_STYLE = dict(body=STEEL, dark=STEEL_D, light=STEEL_L, outline=STEEL_O, holes="screws", center="nut")
TARGET_STYLE = dict(body=STEEL, dark=STEEL_D, light=STEEL_L, outline=STEEL_O, holes="screws", center="nut", mark=RED)
