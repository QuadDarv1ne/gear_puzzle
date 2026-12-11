# -*- coding: utf-8 -*-
"""Класс Game: состояние партии, события, обновление и отрисовка."""

import math
import random
import time as _time

import pygame

from .config import (BTN_H, CAMPAIGN_LEVELS, CELL, CELL_BG, DIFFS,
                     DRIVER_STYLE, FIXED_KEYS, GEAR_R, GEAR_TEETH,
                     GEAR_TOOTH, GOLD, GOLD_L, GOLD_STYLE, GLOW, GREEN, H,
                     HOLE, HOLE_IN, KEYBIND_DEFS, KEYBIND_LABELS, HUD_H,
                     PANEL_W, PASSABLE, PLATE, PLATE_D, RED, ROLL_DEG, SCREW,
                     SIZE_KEY, STAR_PAR, STEEL, STEEL_D, STEEL_L, STEEL_O,
                     STEEL_STYLE, SUB, TARGET_STYLE, TEXT, CELL_LN, W)
from .graphics import (Button, _ellipsize, draw_star, load_font,
                       make_background, make_ghost, make_gear, make_glow,
                       make_ring_glow, make_shadow)
from .levels import (apply_slide, bfs_chain, find_slide, gen_level,
                     is_connected, scrambled_from, solve_hint)
from .sounds import Sounds
from .utils import (_int_or, _pack_cells, _unpack_cells, _valid_daily,
                    calc_stars, default_keybinds, ease_out, fmt_time,
                    key_name, load_records, plural_moves, plural_points,
                    pol, save_continuable, save_records, win_points)


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_icon(make_gear(32, GOLD_STYLE, 10))
        self.win = pygame.display.set_mode((W, H), pygame.RESIZABLE)
        self.screen = pygame.Surface((W, H))  # буфер фиксированного размера
        pygame.display.set_caption("Шестерёнки — механическая головоломка")
        self.clock = pygame.time.Clock()
        self.scale, self.offx, self.offy = 1.0, 0.0, 0.0
        self._fit()
        self._fonts = {}
        self.bg = make_background()
        self.snd = Sounds()
        self.data = load_records()
        self.records = self.data.get("records", {})
        # без numpy звуковой движок эффектов не поднялся; музыка (MP3-треки)
        # от numpy не зависит — доступность музыки считает сам Sounds
        self.snd.enabled = bool(self.data.get("sound", True)) and \
            (self.snd.ok or self.snd.music_ok)
        # громкость фоновой музыки: сохранённая или 50%
        self.snd.music_vol = self.data.get("music_vol", 0.5)
        self.music_hud_t = 0.0        # сколько ещё показывать индикатор громкости
        self.show_ghost = bool(self.data.get("ghost", True))
        self.camp = self.data["campaign"]     # звёзды/рекорды/открытые уровни
        if self.snd.enabled and self.snd.music_vol > 0:
            self.snd.start_music("menu")   # фоновая музыка с самого старта
        self.mouse = (0, 0)
        self.state = "menu"
        self.menu_angle = 0.0
        self.menu_sel = 0             # клавиатурный курсор меню
        self.menu_gear_big = make_gear(84, GOLD_STYLE, 18)
        self.menu_gear_small = make_gear(46, STEEL_STYLE, 12)

        self.gear_cache = {}
        self.shadow = make_shadow(GEAR_R + GEAR_TOOTH + 2)
        self.shadow.set_alpha(110)
        # мягкое кольцо вокруг шестерёнок работающей цепи
        self.ring = make_ring_glow(GEAR_R + GEAR_TOOTH + 5, GLOW)
        # ореол лампы "ВЫХОД" (зелёный/красный — по состоянию цепи)
        self.glow_ok = make_glow(30, GREEN)
        self.glow_no = make_glow(30, RED)
        self.ghost_img = make_ghost()

        self.menu_buttons = self._menu_buttons()
        self.hud_buttons = [
            Button((W - 336, 14, 102, 36), "Меню", "menu", 18),
            Button((W - 226, 14, 102, 36), "Заново", "restart", 18),
            Button((W - 116, 14, 102, 36), "Новая", "new", 18),
        ]
        self.win_buttons = []

        self.grid = None
        self.sparks = []
        self.shake = 0.0
        self.flash = None             # красная вспышка на запретном клике
        self.chain = None
        self.anim = None
        self.fw_angle = 0.0
        self.history = []
        self.hint = None
        self.kb_cursor = None         # курсор клавиатуры на доске (r, c)
        self.kb_dir = None            # направление последней стрелки (dr, dc)
        self.tool_buttons = []
        self.chain_len = 0
        self.chain_goal = 1
        self.chain_progress = 0
        self.win_stars = 0
        self.win_score = 0
        self.new_record = False
        self.daily = None
        self.campaign_idx = None
        self.camp_next = None
        self.camp_prev_stars = 0
        self.camp_new_unlock = False
        self.camp_cards = []
        self.camp_buttons = []
        self.camp_sel = 0
        self.puffs = []
        self.smoke_t = 0.0
        self.data.setdefault("stats", {"games": 0, "wins": 0})

        # ---- управление: пользовательские привязки поверх дефолтов
        self.keybinds = default_keybinds()
        self.keybinds.update(self.data.get("keybinds") or {})
        self.sett_sel = 0             # курсор экрана настроек
        self.sett_capture = None      # действие, ожидающее нажатия клавиши
        self.sett_rows = []           # прямоугольники строк (для кликов)
        self.sett_buttons = []

    # -------------------------------------------------------- шрифты/текст
    def fonts(self, size, text, color=TEXT, bold=False):
        key = (size, bold)
        f = self._fonts.get(key)
        if f is None:
            f = load_font(size, bold)
            self._fonts[key] = f
        return f.render(text, True, color)

    def _ctxt(self, s, size, text, color, center, bold=False, shadow=False):
        img = self.fonts(size, text, color, bold)
        rect = img.get_rect(center=center)
        if shadow:
            # тёмная подложка под крупным заголовком — объёмный вид
            s.blit(self.fonts(size, text, (10, 13, 18), bold), rect.move(2, 3))
        s.blit(img, rect)

    # ------------------------------------------------------------- уровни
    def _setup_board(self, n):
        """Геометрия доски под размер n и ряд чипов под ней."""
        self.n = n
        self.bx = (W - PANEL_W - 40 - n * CELL) // 2
        self.by = (H - HUD_H - n * CELL) // 2 + HUD_H
        self.fly_pos = (W - 165, self.by + CELL * 0.5)
        self.fly_R = 78
        self._make_tool_buttons()
        self._make_hud_buttons()

    def _make_hud_buttons(self):
        """Третья кнопка HUD зависит от режима: в кампании это выбор уровней —
        детерминированный уровень делает кнопку "Новая" клоном "Заново".
        Подписи кнопок победы тоже зависят от привязок — пересобираем."""
        lab, act = (("Уровни", "campaign") if self.campaign_idx is not None
                    else ("Новая", "new"))
        self.hud_buttons = [
            Button((W - 336, 14, 102, 36), "Меню", "menu", 18),
            Button((W - 226, 14, 102, 36), "Заново", "restart", 18),
            Button((W - 116, 14, 102, 36), lab, act, 18),
        ]
        if self.state == "win":
            self._make_win_buttons()

    def _make_win_buttons(self):
        """Кнопки экрана победы с текущими клавишами в скобках."""
        if self.campaign_idx is not None:
            mid = ("Дальше" + self._bind_suffix("new")
                   if self.camp_next is not None
                   else "Ещё раз" + self._bind_suffix("new"))
            self.win_buttons = [
                Button((W // 2 - 305, H - 106, 195, 50),
                       self._labeled("Заново", "restart"), "restart", 19),
                Button((W // 2 - 97, H - 106, 195, 50), mid, "new", 19),
                Button((W // 2 + 111, H - 106, 195, 50),
                       "Уровни (Esc)", "campaign", 19),
            ]
        else:
            self.win_buttons = [
                Button((W // 2 - 305, H - 106, 195, 50),
                       self._labeled("Заново", "restart"), "restart", 19),
                Button((W // 2 - 97, H - 106, 195, 50),
                       self._labeled("Новая", "new"), "new", 19),
                Button((W // 2 + 111, H - 106, 195, 50),
                       "Меню (Esc)", "menu", 19),
            ]

    def _begin_level(self, n):
        """Общий сброс состояния перед началом партии (grid уже готов)."""
        self.n = n
        self.driver_pos = (n - 1, 0)
        self.target_pos = (0, n - 1)
        self.angles = {p: 0.0 for p in self.grid}
        self.anim = None
        self._pending_win = False
        self.chain = None
        self.history = []
        self.hint = None
        self.kb_cursor = None         # курсор клавиатуры — на первую шестерёнку
        self._update_chain()
        self.moves = 0
        self.t0 = _time.time()
        self.win_moves = 0
        self.win_time = 0
        self.win_score = 0
        self.state = "play"
        self.shake = 0.0
        self.flash = None
        self.sparks = []
        self.puffs = []
        self.smoke_t = 0.0
        self.fw_angle = 0.0
        self.snd.stop_whirr()
        self._setup_board(n)
        self.kb_cursor = self._first_gear_cell()

    def _scramble_board(self, solved, n, moves, rng):
        """Перемешать решённый уровень; при сбое — запасной rng и сильнее мешаем."""
        try:
            return scrambled_from(solved, n, moves, rng)
        except RuntimeError:
            alt = random.Random(hash((n, moves, tuple(sorted(solved.items())))))
            return scrambled_from(solved, n, moves * 2, alt)

    def new_level(self, diff, same=False, daily=None):
        daily = _valid_daily(daily)   # мусорная дата — играем обычный уровень
        if daily:
            wd = _time.strptime(daily, "%Y-%m-%d").tm_wday
            diff = ("easy", "normal", "hard")[wd % 3]
        self.daily = daily
        self.diff = diff
        self.campaign_idx = None
        self.camp_next = None
        if self.diff not in DIFFS:       # None при мусорной дате — не падаем
            self.diff = "normal"
        d = DIFFS[self.diff]
        n = d["n"]
        rng = (random.Random("gear-daily-" + daily) if daily else random.Random())
        if same and getattr(self, "solved_grid", None) and self.n == n:
            solved = dict(self.solved_grid)
        else:
            solved = gen_level(n, d["fixed"], d["spare"], rng)
        self.solved_grid = dict(solved)
        self.grid = self._scramble_board(solved, n, d["moves"], rng)
        self._begin_level(n)
        st = self.data.setdefault("stats", {"games": 0, "wins": 0})
        if not same:
            st["games"] += 1          # перезапуск — не "новая партия"
        if diff:
            self.data["last_diff"] = diff
        self._save_state()

    def start_campaign(self, idx):
        """Детерминированный уровень кампании: одинаковый при каждом запуске."""
        idx = max(0, min(len(CAMPAIGN_LEVELS) - 1, int(idx)))
        lv = CAMPAIGN_LEVELS[idx]
        self.daily = None
        self.diff = SIZE_KEY[lv["n"]]
        self.campaign_idx = idx
        self.camp_next = None
        rng = random.Random("gear-campaign-{}".format(idx))
        solved = gen_level(lv["n"], lv["fixed"], lv["spare"], rng)
        self.solved_grid = dict(solved)
        self.grid = self._scramble_board(solved, lv["n"], lv["moves"], rng)
        self._begin_level(lv["n"])
        st = self.data.setdefault("stats", {"games": 0, "wins": 0})
        st["games"] += 1
        self._save_state()

    # --------------------------------------------------- служебные методы
    def _sound_label(self):
        """Метка чипа звука: честная, даже если numpy не установлен.
        Клавиша в подписи — текущая из настроек управления."""
        if not self.snd.ok and not self.snd.music_ok:
            return "Звук: недоступен"
        return "Звук: {}{}".format("вкл" if self.snd.enabled else "выкл",
                                   self._bind_suffix("sound"))

    def _bind_name(self, act, default=""):
        """Имя клавиши действия для подписей интерфейса; пусто, если
        действие отвязано (тогда подпись без клавиши)."""
        b = self.keybinds.get(act) or {}
        code = b.get("key", 0)
        if not code:
            return default
        return key_name(code, b.get("uni") or "")

    def _bind_suffix(self, act, sep="·"):
        n = self._bind_name(act)
        return " {} {}".format(sep, n) if n else ""

    def _labeled(self, base, act):
        """Подпись кнопки с клавишей в скобках ("Заново (R)"); для
        отвязанного действия — просто "Заново"."""
        n = self._bind_name(act)
        return "{} ({})".format(base, n) if n else base

    def _make_tool_buttons(self):
        """Ряд кнопок-"чипов" под доской: подсказка, цель, звук, отмена.
        Клавиши в подписях — текущие из настроек управления."""
        y = self.by + self.n * CELL + 30
        labels = [("Подсказка" + self._bind_suffix("hint"), "hint", False),
                  ("Цель" + self._bind_suffix("ghost"), "ghost", False),
                  (self._sound_label(), "sound",
                   not (self.snd.ok or self.snd.music_ok)),
                  ("Отмена" + self._bind_suffix("undo"), "undo", False)]
        w, gap = 178, 14
        total = w * len(labels) + gap * (len(labels) - 1)
        x0 = (W - total) // 2
        self.tool_buttons = [Button((x0 + i * (w + gap), y, w, 30), lb, act, 17,
                                    disabled=dis)
                             for i, (lb, act, dis) in enumerate(labels)]

    def _refresh_tool_chips(self):
        """Пересобрать чипы под доской (после смены привязок/звука)."""
        if self.grid is not None:
            self._make_tool_buttons()

    def _refresh_sound_chip(self):
        for b in self.tool_buttons:
            if b.action == "sound":
                b.label = self._sound_label()

    @staticmethod
    def _volume_key(e, kind):
        """Клавиши −/+ громкости: scancode и символ (русская раскладка).

        Пустой unicode у стрелок и др. служебных клавиш не должен совпадать
        с проверкой символа ("" in "-–—" в Python истинно).
        """
        u = getattr(e, "unicode", "") or ""
        if not u:
            if kind == "minus":
                return e.key in (pygame.K_MINUS, pygame.K_KP_MINUS)
            if kind == "plus":
                return e.key in (pygame.K_EQUALS, pygame.K_PLUS,
                                 pygame.K_KP_PLUS)
            return False
        if kind == "minus":
            return e.key in (pygame.K_MINUS, pygame.K_KP_MINUS) or u in "-–—"
        if kind == "plus":
            return e.key in (pygame.K_EQUALS, pygame.K_PLUS,
                             pygame.K_KP_PLUS) or u in "+="
        return False

    def _music_volume_change(self, delta=None, mute=False):
        """Изменить громкость музыки (−/+ шаг 10%, 0 — заглушить) и
        показать индикатор поверх HUD."""
        if not self.snd.ok and not self.snd.music_ok:
            self.snd.deny()
            return
        old = self.snd.music_vol
        if mute:
            vol = 0.0
        elif delta is not None:
            vol = old + delta
        else:
            vol = old
        self.snd.set_music_volume(vol)
        if abs(self.snd.music_vol - old) < 1e-6:
            self.snd.deny()
            return
        if self.snd.music_vol > 0 and self.snd.enabled:
            # после заглушения/выключения звука — тема по текущему экрану
            self.snd.start_music(self._music_track())
        self.data["music_vol"] = round(self.snd.music_vol, 2)
        save_records(self.data)
        self.music_hud_t = 1.6
        self.snd.click()

    def _music_track(self):
        """Тема фоновой музыки по текущему состоянию игры."""
        if self.state == "settings":
            return "settings"
        if self.state in ("menu", "campaign"):
            return "menu"
        return "play"                    # игра и экран победы

    def _music_hud(self, s):
        """Индикатор громкости музыки поверх HUD (появляется на 1.6 с)."""
        if self.music_hud_t <= 0:
            return
        vol = self.snd.music_vol
        label = "Музыка: {}%".format(round(vol * 100))
        bar_w, bar_h = 180, 10
        x = W - 336 - bar_w // 2 - 24
        y = HUD_H + 12                   # под шапкой: не перекрывает кнопки
        img = self.fonts(16, label, TEXT, True)
        s.blit(img, img.get_rect(midright=(x - 12, y + bar_h // 2)))
        pygame.draw.rect(s, HOLE, (x, y, bar_w, bar_h), border_radius=5)
        fill_w = int(bar_w * vol)
        if fill_w > 0:
            pygame.draw.rect(s, GLOW, (x, y, fill_w, bar_h), border_radius=5)
        pygame.draw.rect(s, CELL_LN, (x, y, bar_w, bar_h), 2, border_radius=5)

    def _update_chain(self):
        """Сколько шестерёнок сцеплено с мотором сейчас и сколько в сборке."""
        comp = bfs_chain(self.grid, self.n, self.driver_pos)
        self.chain_len = len(comp)
        goal = bfs_chain(self.solved_grid, self.n, self.driver_pos)
        self.chain_goal = len(goal)
        # прогресс сборки: сцепленные клетки, где шестерёнка и должна стоять.
        # Запасные шестерёнки вне решения не должны наполнять счётчик:
        # иначе "Цепь: 7 / 7" и полный бар при разомкнутой цепи (счётчик лжёт,
        # игрок думает, что игра сломана). До победы progress < goal всегда:
        # если все клетки сборки сцеплены с мотором, цель уже в компоненте.
        self.chain_progress = sum(1 for p in comp if p in goal)

    def _undo(self):
        if self.state != "play" or self.anim or not self.history:
            self.snd.deny()
            return
        self.grid, self.angles, self.moves = self.history.pop()
        self._pending_win = False
        self.hint = None
        self._sync_kb_cursor()
        self._update_chain()
        self._save_state()               # отмена — тоже изменение партии
        self.snd.click()

    def _hint(self):
        """Подсказать ход, ведущий к замыканию цепи.

        Сначала beam search по состояниям (solve_hint) — он находит ход даже
        там, где жадный выбор застревает в цикле. Если решатель не справился,
        откатываемся к жадной эвристике (запасной вариант). Ход — это клетка
        плюс направление: find_slide без направления может выбрать другой
        сдвиг той же клетки, и подсказка не приведёт к цели.
        """
        if self.state != "play" or self.anim:
            self.snd.deny()
            return
        move = solve_hint(self.grid, self.solved_grid, self.n)
        if move is None:
            move = self._hint_greedy()
        if move is None:
            self.snd.deny()
            return
        self.hint = dict(cell=move[0], dir=move[1], t=2.8)
        self.snd.click()

    def _hint_greedy(self):
        """Запасной жадный поиск: максимум сцепленных/на месте шестерёнок."""
        best, best_key = None, None
        for p, v in self.grid.items():
            if v != "gear":
                continue
            pairs = find_slide(self.grid, self.n, p)
            if not pairs:
                continue
            g2 = dict(self.grid)
            apply_slide(g2, {}, pairs)
            comp = bfs_chain(g2, self.n, self.driver_pos)
            in_place = sum(1 for q, val in g2.items()
                           if val == "gear" and self.solved_grid.get(q) == "gear")
            dist = min(abs(self.target_pos[0] - q[0]) + abs(self.target_pos[1] - q[1])
                       for q in comp)
            key = (1 if self.target_pos in comp else 0, in_place, len(comp), -dist)
            if best_key is None or key > best_key:
                src, dst = pairs[-1]
                best_key, best = key, (p, (dst[0] - src[0], dst[1] - src[1]))
        return best

    # ------------------------------------------- окно / сохранение / меню
    def _fit(self, ww=None, wh=None):
        """Масштаб и отступы для вписывания буфера в окно (letterbox)."""
        if ww is None:
            ww, wh = pygame.display.get_surface().get_size()
        # защита от вырожденного окна (свернуто/0 px) — деление на ноль недопустимо
        self.scale = max(0.05, min(ww / W, wh / H))
        self.offx = (ww - W * self.scale) / 2.0
        self.offy = (wh - H * self.scale) / 2.0

    def _toggle_fullscreen(self):
        """Переключение полного экрана с защитой от сбоев драйвера."""
        try:
            pygame.display.toggle_fullscreen()
        except pygame.error:
            # некоторые драйверы/виртуальные машины не поддерживают toggle
            # на лету — пробуем пересоздать поверхность
            try:
                flags = pygame.display.get_surface().get_flags()
                full = bool(flags & pygame.FULLSCREEN)
                pygame.display.set_mode((W, H),
                                        pygame.FULLSCREEN if not full else pygame.RESIZABLE)
                self._fit()
            except pygame.error:
                pass  # не ломать игру при любом сбое

    def _map_pos(self, pos):
        sc = self.scale or 1.0
        return (int((pos[0] - self.offx) / sc), int((pos[1] - self.offy) / sc))

    def present(self):
        """Буфер фиксированного размера → окно (с полосами при иной пропорции)."""
        win = pygame.display.get_surface()
        ww, wh = win.get_size()
        if abs(self.scale - min(ww / W, wh / H)) > 1e-6:
            self._fit(ww, wh)
        if abs(self.scale - 1.0) < 1e-6 and abs(self.offx) < 1e-6 \
                and abs(self.offy) < 1e-6:
            win.blit(self.screen, (0, 0))
        else:
            tw = max(1, int(round(W * self.scale)))
            th = max(1, int(round(H * self.scale)))
            img = pygame.transform.smoothscale(self.screen, (tw, th))
            win.fill((10, 13, 18))
            win.blit(img, (int(self.offx), int(self.offy)))
        pygame.display.flip()

    def _menu_buttons(self):
        labels = [("4×4 · лёгкая", ("diff", "easy")),
                  ("5×5 · средняя", ("diff", "normal")),
                  ("6×6 · сложная", ("diff", "hard")),
                  ("Вызов дня", "daily"),
                  ("Кампания", "campaign")]
        w, gap = 200, 24
        total = w * len(labels) + gap * (len(labels) - 1)
        x0 = (W - total) // 2
        btns = [Button((x0 + i * (w + gap), 468, w, 56), lb, act, 19)
                for i, (lb, act) in enumerate(labels)]
        # кнопка настроек управления — справа под «Продолжить»
        btns.append(Button((W - 324, 82, 300, 40), "Управление",
                           "settings", 17))
        sv = self.data.get("save")
        # сохранение могло быть испорчено вручную (records-файл редактируют
        # и ломают): кнопку "Продолжить" строим только для данных, которые
        # реально можно продолжить — иначе TypeError/AttributeError на старте
        # или мёртвая кнопка, которая ничего не делает
        if save_continuable(sv):
            n = sv["n"]
            ci = sv.get("campaign")
            if isinstance(ci, int) and not isinstance(ci, bool):
                lab = "Продолжить · кампания {}".format(ci + 1)
            else:
                mv = min(999999, _int_or(sv.get("moves", 0)))
                lab = "Продолжить · {}×{} · {} ход.".format(n, n, mv)
            btns.append(Button((W - 324, 22, 300, 52), lab, "continue", 18))
        return btns

    def _save_state(self):
        if self.state != "play" or self.grid is None:
            return
        self.data["save"] = dict(
            diff=self.diff, daily=self.daily, n=self.n,
            campaign=self.campaign_idx,
            grid=_pack_cells(self.grid), solved=_pack_cells(self.solved_grid),
            angles=_pack_cells({k: round(float(v), 1)
                                for k, v in self.angles.items()}),
            moves=self.moves, elapsed=round(_time.time() - self.t0, 1))
        save_records(self.data)

    def _load_save(self):
        sv = self.data.get("save")
        if not save_continuable(sv):
            if sv is not None:
                self.data["save"] = None
                save_records(self.data)
                self.menu_buttons = self._menu_buttons()
                self.snd.deny()
            return
        try:
            n = int(sv["n"])
            grid = _unpack_cells(sv["grid"])
            solved = _unpack_cells(sv["solved"])
            angles = {k: float(v)
                      for k, v in _unpack_cells(sv["angles"]).items()}
            if n not in (4, 5, 6) or len(grid) != n * n or len(solved) != n * n:
                raise ValueError("битый сохранённый уровень")
            if not any(v == "driver" for v in grid.values()) \
                    or not any(v == "target" for v in grid.values()) \
                    or not any(v == "driver" for v in solved.values()) \
                    or not any(v == "target" for v in solved.values()):
                raise ValueError("в сохранении нет мотора или выхода")
            camp = sv.get("campaign")
            if camp is not None:
                camp = int(camp)
                if not 0 <= camp < len(CAMPAIGN_LEVELS):
                    raise ValueError("битый номер уровня кампании")
            # счётчики тоже валидируем в try: мусор в файле не должен ронять игру
            moves = max(0, int(sv.get("moves", 0)))
            elapsed = max(0.0, min(float(sv.get("elapsed", 0.0)),
                                   3599999.0))   # cap совпадает с fmt_time
        except Exception:
            self.data["save"] = None
            save_records(self.data)
            # кнопка "Продолжить" больше не имеет смысла — убираем её из меню
            # сразу, чтобы она не висела мёртвой до первого действия в меню
            self.menu_buttons = self._menu_buttons()
            self.snd.deny()
            return
        diff = sv.get("diff", "normal")
        self.diff = diff if diff in DIFFS else "normal"
        if DIFFS[self.diff]["n"] != n:
            # метка сложности и паритет звёзд должны совпадать с реальной доской
            # (в файле diff могли править руками)
            self.diff = SIZE_KEY[n]
        self.daily = _valid_daily(sv.get("daily"))
        self.campaign_idx = camp         # нормализованный int, не float/bool
        self.camp_next = None
        self.driver_pos = (n - 1, 0)      # мотор/выход: _load_save не проходит
        self.target_pos = (0, n - 1)      # через _begin_level — нужны всегда
        self.grid, self.solved_grid, self.angles = grid, solved, angles
        self.anim = None
        self._pending_win = False
        self.chain = None
        self.history = []
        self.hint = None
        self.moves = moves
        self.t0 = _time.time() - elapsed
        self.win_moves = 0
        self.win_time = 0
        self.win_score = 0
        self.state = "play"
        self.shake = 0.0
        self.flash = None
        self.sparks = []
        self.puffs = []
        self.smoke_t = 0.0
        self.fw_angle = 0.0
        self.snd.stop_whirr()
        self._setup_board(n)
        self.kb_cursor = self._first_gear_cell()
        self._update_chain()
        if is_connected(self.grid, n):
            # партия была сохранена уже с замкнутой цепью (Esc во время
            # победной анимации) — доигрываем победу, а не показываем
            # собранный механизм с лампой "цепь разомкнута"
            self._trigger_win()

    # ------------------------------------------------------------- события
    def _bound_action(self, e):
        """Действие по нажатию: сравниваем код клавиши из привязок.
        Юникод-совпадение (русская раскладка) тоже принимаем: пользователь
        мог оставить дефолт, а физическая клавиша та же в обеих раскладках."""
        u = (getattr(e, "unicode", "") or "").lower()
        for act, b in self.keybinds.items():
            code = b.get("key", 0)
            if not code:
                continue
            if e.key == code:
                return act
            uni = (b.get("uni") or "").lower()
            if uni and u == uni and e.key != pygame.K_ESCAPE:
                return act
        return None

    def handle_event(self, e):
        if e.type == pygame.VIDEORESIZE:
            self._fit(e.w, e.h)
            return
        if e.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN,
                      pygame.MOUSEBUTTONUP) and hasattr(e, "pos"):
            e.pos = self._map_pos(e.pos)
        if e.type == pygame.MOUSEMOTION:
            self.mouse = e.pos
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 3:
            if self.state == "play":
                self._undo()
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.mouse = e.pos
            if self.state == "menu":
                for i, b in enumerate(self.menu_buttons):
                    if b.hit(e.pos):
                        self.menu_sel = i      # курсор клавиатуры следует за мышью
                        self._action(b.action)
                        return
            elif self.state == "play":
                for b in self.hud_buttons + self.tool_buttons:
                    if b.hit(e.pos):
                        self._action(b.action)
                        return
                if self.anim:
                    return
                cell = self._cell_at(e.pos)
                if not cell:
                    return
                self.kb_cursor = cell            # мышь и клавиатура — один курсор
                v = self.grid.get(cell)
                if v == "gear":
                    # направление подсказывает сама точка клика: верх/низ/
                    # лево/право от центра клетки — куда катить шестерёнку
                    direction = self._click_direction(e.pos, cell)
                    if direction is not None:
                        self.kb_dir = direction
                    pairs = find_slide(self.grid, self.n, cell, direction)
                    if not pairs:
                        # в эту сторону хода нет — пробуем ближайшую пустоту,
                        # чтобы клик по центру клетки работал как раньше
                        pairs = find_slide(self.grid, self.n, cell)
                    if pairs:
                        self.kb_cursor = pairs[-1][1]   # как Shift+стрелка / Enter
                        self._do_slide(pairs)
                    else:
                        self.snd.deny()
                        self._flash_cell(cell)      # визуальный отказ
                elif v is not None:
                    self.snd.deny()
                    self._flash_cell(cell)          # закреплена намертво
            elif self.state == "campaign":
                for card in self.camp_cards:
                    if card["rect"].collidepoint(e.pos):
                        if card["locked"]:
                            self.snd.deny()
                            self._flash_rect(card["rect"], 14)
                        else:
                            self._action(("camp", card["idx"]))
                        return
                for b in self.camp_buttons:
                    if b.hit(e.pos):
                        self._action(b.action)
                        return
            elif self.state == "win":
                for b in self.win_buttons + self.hud_buttons:
                    if b.hit(e.pos):
                        self._action(b.action)
                        return
            elif self.state == "settings":
                for i, rect in enumerate(self.sett_rows):
                    if rect.collidepoint(e.pos):
                        self.sett_sel = i
                        self._start_capture()
                        return
                for b in self.sett_buttons:
                    if b.hit(e.pos):
                        self._action(b.action)
                        return
        elif e.type == pygame.KEYDOWN:
            u = (getattr(e, "unicode", "") or "").lower()
            # F11 в любой раскладке; латинская F — только если это точно "f"
            # (в русской раскладке клавиша F — это буква "а", и полный экран
            # не должен включаться при наборе текста). При активном захвате
            # клавиши F11 не трогаем: полный экран не переключается посреди
            # захвата и не назначается на действие (он фиксирован).
            f11 = e.key == pygame.K_F11 or (e.key == pygame.K_f and u == "f")
            if f11 and not (self.state == "settings"
                            and self.sett_capture is not None):
                self._toggle_fullscreen()
                self._fit()
            elif self.state == "settings" and self.sett_capture is not None:
                # при захвате клавиши громкость не трогаем: −/+/0 это буквы/цифры
                self._settings_key(e)
            elif self._volume_key(e, "minus"):
                self._music_volume_change(delta=-0.1)
            elif self._volume_key(e, "plus"):
                self._music_volume_change(delta=0.1)
            elif e.key == pygame.K_0 and self.state != "campaign":
                self._music_volume_change(mute=True)   # 0 — мгновенно тихо
            elif e.key == pygame.K_ESCAPE:
                if self.state == "settings":
                    if self.sett_capture is not None:
                        self.sett_capture = None   # отмена захвата клавиши
                        self.snd.click()
                    else:
                        self._action("menu")
                elif self.state == "win" and self.campaign_idx is not None:
                    self._action("campaign")   # Esc — к выбору уровней кампании
                elif self.state in ("play", "win", "campaign"):
                    self._action("menu")
            elif self.state == "settings":
                self._settings_key(e)
            elif self.state == "campaign":
                unl = self.camp["unlocked"]
                self.camp_sel = max(0, min(unl - 1, self.camp_sel))
                moved = None
                if self._bound_action(e) == "sound":
                    self._action("sound")          # звук и на этом экране
                elif e.key == pygame.K_LEFT:
                    moved = max(0, self.camp_sel - 1)
                elif e.key == pygame.K_RIGHT:
                    moved = min(unl - 1, self.camp_sel + 1)
                elif e.key == pygame.K_UP:
                    moved = max(0, self.camp_sel - 4)
                elif e.key == pygame.K_DOWN:
                    moved = min(unl - 1, self.camp_sel + 4)
                elif e.key == pygame.K_HOME:
                    moved = 0
                elif e.key == pygame.K_END:
                    moved = unl - 1
                elif u and u in "0123456789":   # не isdigit: "²" сломал бы int();
                    # и обязательно без пустой строки — "" входит в любую строку
                    moved = 9 if u == "0" else int(u) - 1
                if moved is not None:
                    if 0 <= moved < unl:
                        if moved != self.camp_sel:
                            self.camp_sel = moved
                            self.snd.click()
                    else:
                        self.snd.deny()
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                               pygame.K_SPACE):
                    if self.camp_sel < unl:
                        self._action(("camp", self.camp_sel))
                    else:
                        self.snd.deny()
            elif self.state == "menu":
                # клавиатурная навигация: стрелки/Home/End — выбор,
                # Enter/пробел — пуск выбранного режима, C — продолжить
                nbtn = len(self.menu_buttons)
                self.menu_sel = max(0, min(nbtn - 1, self.menu_sel))
                moved = None
                if e.key in (pygame.K_LEFT, pygame.K_UP):
                    moved = self.menu_sel - 1
                elif e.key in (pygame.K_RIGHT, pygame.K_DOWN):
                    moved = self.menu_sel + 1
                elif e.key == pygame.K_HOME:
                    moved = 0
                elif e.key == pygame.K_END:
                    moved = nbtn - 1
                if moved is not None:
                    if 0 <= moved < nbtn:
                        self.menu_sel = moved
                        self.snd.click()
                    else:
                        self.snd.deny()
                elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER,
                               pygame.K_SPACE):
                    self.snd.click()
                    self._action(self.menu_buttons[self.menu_sel].action)
                else:
                    act = self._bound_action(e)
                    if act == "continue" and save_continuable(self.data.get("save")):
                        self._action("continue")
                    elif act == "sound":
                        self._action("sound")
            elif self.state == "play" and e.key in (pygame.K_LEFT,
                                                    pygame.K_RIGHT,
                                                    pygame.K_UP,
                                                    pygame.K_DOWN):
                dr, dc = 0, 0
                if e.key == pygame.K_UP:
                    dr = -1
                elif e.key == pygame.K_DOWN:
                    dr = 1
                elif e.key == pygame.K_LEFT:
                    dc = -1
                elif e.key == pygame.K_RIGHT:
                    dc = 1
                # Shift+стрелка — сдвиг шестерёнки; стрелка — навигация курсора
                shift = bool(getattr(e, "mod", 0) & pygame.KMOD_SHIFT)
                self._kb_move(dr, dc, shift=shift)
            elif self.state == "play" and e.key in (pygame.K_RETURN,
                                                    pygame.K_KP_ENTER,
                                                    pygame.K_SPACE):
                self._kb_activate()
            else:
                act = self._bound_action(e)
                if act == "undo" and self.state == "play":
                    self._action("undo")
                elif act == "hint" and self.state == "play":
                    self._action("hint")
                elif act == "ghost" and self.state == "play":
                    self._action("ghost")
                elif act == "restart" and self.state in ("play", "win"):
                    self._action("restart")
                elif act == "new" and self.state in ("play", "win"):
                    self._action("new")
                elif act == "sound" and self.state != "settings":
                    self._action("sound")

    def _action(self, act):
        if isinstance(act, tuple) and act[0] == "diff":
            self.new_level(act[1])
        elif isinstance(act, tuple) and act[0] == "camp":
            self.start_campaign(act[1])
        elif act == "restart":
            if self.campaign_idx is not None:
                self.start_campaign(self.campaign_idx)
            else:
                self.new_level(self.diff, same=True, daily=self.daily)
        elif act == "new":
            if self.campaign_idx is not None:
                # кампания: после победы — следующий уровень, иначе заново
                if self.state == "win" and self.camp_next is not None:
                    self.start_campaign(self.camp_next)
                else:
                    self.start_campaign(self.campaign_idx)
            else:
                self.new_level(self.diff, daily=self.daily)
        elif act == "daily":
            self.new_level(None, daily=_time.strftime("%Y-%m-%d"))
        elif act == "continue":
            self._load_save()
        elif act == "campaign":
            self.snd.stop_whirr()      # вышли с экрана победы — гул не нужен
            self.state = "campaign"
            self.flash = None
            self.camp_cards = self._campaign_cards()
            # выбор по умолчанию: первый непройденный из открытых уровней
            unl = self.camp["unlocked"]
            sel = unl - 1
            for i in range(unl):
                if self.camp["best"][i] is None:
                    sel = i
                    break
            self.camp_sel = max(0, min(unl - 1, sel))
            self.camp_buttons = [Button((W // 2 - 105, 736, 210, 50),
                                        "Меню (Esc)", "menu", 19)]
        elif act == "undo":
            self._undo()
        elif act == "hint":
            self._hint()
        elif act == "ghost":
            self.show_ghost = not self.show_ghost
            self.data["ghost"] = self.show_ghost
            save_records(self.data)
            self.snd.click()
        elif act == "sound":
            if not self.snd.ok and not self.snd.music_ok:
                # ни numpy, ни треков — звук невозможен: чип неактивен,
                # а клик — красная вспышка вместо бесполезного переключения
                if self.state == "play":
                    for b in self.tool_buttons:
                        if b.action == "sound":
                            self._flash_rect(b.rect, 10)
                return
            enabled = self.snd.toggle()
            self.data["sound"] = enabled
            save_records(self.data)
            self._refresh_sound_chip()
            if enabled and self.snd.music_vol > 0:
                # звук вернули — музыка продолжается с темы текущего экрана
                self.snd.start_music(self._music_track())
            if enabled and self.state == "win":
                # тот же тон, что звучал при победе, а не дефолтные 90 Гц
                self.snd.start_whirr(getattr(self, "_win_hz", 90))
            self.snd.click()
        elif act == "menu":
            self._save_state()
            self.snd.stop_whirr()
            self.flash = None
            self.state = "menu"
            self.menu_buttons = self._menu_buttons()
        elif act == "settings":
            self._open_settings()
        elif act == "kb_reset":
            self._kb_reset()

    def _flash_rect(self, rect, radius=12):
        """Красная вспышка на прямоугольнике: клик в запретное место."""
        self.flash = dict(rect=rect.copy(), t=0.45, life=0.45, col=RED,
                          radius=radius)

    def _flash_cell(self, cell):
        """Вспышка на клетке доски (закреплённая/неподвижная шестерёнка)."""
        self._flash_rect(pygame.Rect(int(self.bx + cell[1] * CELL) + 3,
                                     int(self.by + cell[0] * CELL) + 3,
                                     CELL - 6, CELL - 6))

    def _cell_at(self, pos):
        if self.grid is None:
            return None
        c = int((pos[0] - self.bx) // CELL)
        r = int((pos[1] - self.by) // CELL)
        if 0 <= r < self.n and 0 <= c < self.n:
            return (r, c)
        return None

    def _first_gear_cell(self):
        """Первая золотая шестерёнка (по-row) — стартовая позиция курсора."""
        if not self.grid:
            return None
        for r in range(self.n):
            for c in range(self.n):
                if self.grid.get((r, c)) == "gear":
                    return (r, c)
        return None

    def _sync_kb_cursor(self):
        """Клавиатурный курсор остаётся в пределах доски после undo/load."""
        if self.kb_cursor is None:
            self.kb_cursor = self._first_gear_cell()
            return
        r, c = self.kb_cursor
        if not (0 <= r < self.n and 0 <= c < self.n):
            self.kb_cursor = self._first_gear_cell()

    def _kb_move(self, dr, dc, shift=False):
        """Стрелки на доске: без Shift — перемещение клавиатурного курсора
        (в пределах доски); с Shift — покатить золотую шестерёнку под
        курсором в этом направлении (курсор следует за ней). Направление
        запоминается и для Enter."""
        self.kb_dir = (dr, dc)
        if self.state != "play" or self.anim:
            return
        if self.kb_cursor is None:
            self.kb_cursor = self._first_gear_cell()
            if self.kb_cursor is not None:
                self.snd.click()
            return
        cell = self.kb_cursor
        if shift:
            if self.grid.get(cell) == "gear":
                pairs = find_slide(self.grid, self.n, cell, (dr, dc))
                if pairs:
                    # pairs[-1] — сдвиг самой шестерёнки под курсором в
                    # соседнюю клетку по направлению; курсор едет вместе с ней
                    self.kb_cursor = pairs[-1][1]
                    self._do_slide(pairs)
                else:
                    self.snd.deny()
                    self._flash_cell(cell)   # в эту сторону хода нет
                return
            # под курсором не шестерёнка — Shift не имеет смысла, просто
            # ведём курсор дальше (навигация без наказания)
        nr = min(self.n - 1, max(0, cell[0] + dr))
        nc = min(self.n - 1, max(0, cell[1] + dc))
        if (nr, nc) != cell:
            self.kb_cursor = (nr, nc)
            self.snd.click()

    def _kb_activate(self):
        """Enter/пробел на доске: сдвинуть золотую шестерёнку под курсором
        в направлении последней стрелки (как клик по половине клетки).
        Без направления — ближайшая пустая клетка, как раньше."""
        if self.state != "play" or self.anim:
            return
        cell = self.kb_cursor if self.kb_cursor is not None \
            else self._first_gear_cell()
        if cell is None:
            self.snd.deny()
            return
        self.kb_cursor = cell
        v = self.grid.get(cell)
        if v == "gear":
            pairs = find_slide(self.grid, self.n, cell, self.kb_dir)
            if not pairs:
                pairs = find_slide(self.grid, self.n, cell)
            if pairs:
                self.kb_cursor = pairs[-1][1]   # курсор следует за шестерёнкой
                self._do_slide(pairs)
            else:
                self.snd.deny()
                self._flash_cell(cell)      # шестерёнка не может сдвинуться
        else:
            self.snd.deny()
            self._flash_cell(cell)   # пустая/закреплённая — честный отклик

    def _do_slide(self, pairs):
        self.history.append((dict(self.grid), dict(self.angles), self.moves))
        if len(self.history) > 400:
            del self.history[0]
        apply_slide(self.grid, self.angles, pairs)
        self.moves += 1
        self.hint = None
        src, dst = pairs[0]
        sign = 1.0 if (dst[1] - src[1]) + (dst[0] - src[0]) > 0 else -1.0
        self.anim = dict(pairs=pairs, t=0.0, dur=90 + 30 * len(pairs),
                         roll_map={d: sign for _, d in pairs})
        self.snd.slide(len(pairs))
        self._update_chain()
        self._pending_win = is_connected(self.grid, self.n)
        self._save_state()               # автосохранение после каждого хода

    def _trigger_win(self):
        self.state = "win"
        self.t_win = _time.time()
        self.chain = bfs_chain(self.grid, self.n, self.driver_pos)
        self.win_moves = self.moves
        self.win_time = _time.time() - self.t0
        self.win_stars = calc_stars(self.diff, self.win_moves)
        self.camp_prev_stars = 0
        self.camp_new_unlock = False
        if self.campaign_idx is not None:
            # ---- прогресс кампании: звёзды, лучшее число ходов, открытие
            i = self.campaign_idx
            self.camp_prev_stars = self.camp["stars"][i]
            if self.win_stars > self.camp["stars"][i]:
                self.camp["stars"][i] = self.win_stars
            best = self.camp["best"][i]
            prev_pts = win_points(self.diff, best, campaign=True) \
                if best is not None else 0
            if best is None or self.win_moves < best:
                self.camp["best"][i] = self.win_moves
            if self.camp["unlocked"] < i + 2 and i + 1 < len(CAMPAIGN_LEVELS):
                self.camp["unlocked"] = i + 2
                self.camp_new_unlock = True
            self.camp_next = i + 1 if i + 1 < len(CAMPAIGN_LEVELS) else None
            self.data["campaign"] = self.camp
            self.win_score = max(0, win_points(self.diff, self.win_moves,
                                               campaign=True) - prev_pts)
            self._make_win_buttons()
        else:
            # после кампании кнопки победы могли остаться "кампанскими" —
            # для свободной игры/вызова дня всегда строим свои
            self._make_win_buttons()
            today = _time.strftime("%Y-%m-%d")
            rk = "daily" if self.daily else self.diff
            rec = self.records.get(rk)
            if rk == "daily" and rec and rec.get("date") != today:
                rec = None
            self.new_record = (rec is None or self.win_moves < rec["moves"]
                               or (self.win_moves == rec["moves"]
                                   and self.win_time < rec["time"]))
            if self.new_record:
                entry = dict(moves=self.win_moves, time=round(self.win_time, 1))
                if rk == "daily":
                    entry["date"] = today
                self.records[rk] = entry
                self.data["records"] = self.records
            pts = win_points(self.diff, self.win_moves, daily=bool(self.daily))
            prev_pts = win_points(self.diff, rec["moves"],
                                  daily=bool(self.daily)) if rec else 0
            self.win_score = max(0, pts - prev_pts)
        self.data["score"] = self.data.get("score", 0) + self.win_score
        st = self.data.setdefault("stats", {"games": 0, "wins": 0})
        st["wins"] += 1
        self.data["save"] = None          # партия завершена — продолжать нечего
        save_records(self.data)
        for p, d in self.chain.items():
            self.angles[p] = self.angles.get(p, 0.0) + (d % 2) * 15.0
        self.snd.win()
        self._win_hz = 70 + 5 * min(8, self.chain_len)   # тон гула — по цепи
        self.snd.start_whirr(self._win_hz)
        self.shake = 0.6
        fx, fy = self.fly_pos
        self.sparks = []
        for _ in range(48):
            if random.random() < 0.6:
                a = random.uniform(0, 2 * math.pi)
                rr = random.uniform(20, self.fly_R)
                x, y = fx + rr * math.cos(a), fy + rr * math.sin(a)
            else:
                tx = self.bx + (self.n - 1) * CELL + CELL / 2
                ty = self.by + CELL / 2
                x, y = tx + random.uniform(-20, 20), ty + random.uniform(-20, 20)
            sp = random.uniform(90, 330)
            ang = random.uniform(-math.pi, 0)
            life = random.uniform(0.7, 1.5)
            self.sparks.append(dict(
                x=x, y=y, vx=math.cos(ang) * sp, vy=math.sin(ang) * sp - 120,
                life=life, life0=life, r=random.uniform(2, 4.5),
                col=random.choice((GOLD_L, GOLD, STEEL_L))))

    # ------------------------------------------------------------- обновление
    def update(self, dt):
        self.mouse = self._map_pos(pygame.mouse.get_pos())
        if self.music_hud_t > 0:
            self.music_hud_t = max(0.0, self.music_hud_t - dt)
        if self.snd.music_ok and self.snd.enabled and self.snd.music_vol > 0:
            # смена экрана — смена музыкальной темы (та же тема = no-op)
            self.snd.start_music(self._music_track())
        if self.flash:
            self.flash["t"] -= dt
            if self.flash["t"] <= 0:
                self.flash = None
        if self.state == "menu":
            self.menu_angle = (self.menu_angle + 24 * dt) % 360
            return
        if self.state in ("campaign", "settings"):
            return
        if self.hint:
            self.hint["t"] -= dt
            if self.hint["t"] <= 0:
                self.hint = None
        now = _time.time()
        if self.anim:
            self.anim["t"] += dt * 1000
            if self.anim["t"] >= self.anim["dur"]:
                for dst, sign in self.anim["roll_map"].items():
                    self.angles[dst] = self.angles.get(dst, 0.0) + sign * ROLL_DEG
                self.anim = None
                if self._pending_win:
                    self._trigger_win()
        if self.state == "play" and not self.anim:
            # мотор "пытается" крутиться — шестерёнка слегка дёргается
            self.angles[self.driver_pos] = 10 * math.sin(now * 3)
        if self.state == "win":
            k = min(1.0, (now - self.t_win))          # плавный разгон
            w = 84 * (0.25 + 0.75 * k)
            for p, d in self.chain.items():
                dr = 1.0 if d % 2 == 0 else -1.0
                self.angles[p] = self.angles.get(p, 0.0) + dr * w * dt
            self.fw_angle = (self.fw_angle + 210 * k * dt) % 360
            # мотор "дымит" — механизм усердно работает
            self.smoke_t -= dt
            if self.smoke_t <= 0 and len(self.puffs) < 40:
                self.smoke_t = 0.22
                mx = self.bx + CELL * 0.5 - 66
                my = self.by + (self.n - 1) * CELL + CELL * 0.5 - 36
                self.puffs.append(dict(
                    x=mx + random.uniform(-7, 7), y=my,
                    vx=random.uniform(-9, 9), vy=random.uniform(-48, -30),
                    r0=random.uniform(5, 9), t=0.0,
                    life=random.uniform(1.2, 1.9)))
        self.shake = max(0.0, self.shake - dt * 1.6)
        for pf in self.puffs:
            pf["t"] += dt
            pf["x"] += pf["vx"] * dt
            pf["y"] += pf["vy"] * dt
        self.puffs = [pf for pf in self.puffs if pf["t"] < pf["life"]]
        for sp in self.sparks:
            sp["x"] += sp["vx"] * dt
            sp["y"] += sp["vy"] * dt
            sp["vy"] += 460 * dt
            sp["life"] -= dt
        self.sparks = [s for s in self.sparks if s["life"] > 0]

    # ------------------------------------------------------------- отрисовка
    def draw(self):
        s = self.screen
        s.blit(self.bg, (0, 0))
        if self.state == "menu":
            self._draw_menu(s)
        elif self.state == "settings":
            self._draw_settings(s)
        elif self.state == "campaign":
            self._draw_campaign(s)
        else:
            self._draw_play(s)
            if self.state == "win":
                self._draw_win(s)
        self._music_hud(s)      # индикатор громкости — поверх любого экрана

    def _draw_menu(self, s):
        # логотип: две сцепленные шестерёнки
        cx, cy = W // 2, 190
        img_b = pygame.transform.rotate(self.menu_gear_big, self.menu_angle)
        s.blit(img_b, img_b.get_rect(center=(cx, cy)))
        img_s = pygame.transform.rotate(self.menu_gear_small, -self.menu_angle * 1.83 + 15)
        s.blit(img_s, img_s.get_rect(center=(cx - 143, cy)))
        self._ctxt(s, 64, "ШЕСТЕРЁНКИ", GOLD_L, (W // 2, 322), bold=True, shadow=True)
        self._ctxt(s, 22, "скользящая головоломка с шестерёнками в духе Lost in Play",
                   SUB, (W // 2, 372))
        self._ctxt(s, 20, "Выбери размер доски и собери механизм:", TEXT, (W // 2, 428))
        today = _time.strftime("%Y-%m-%d")
        sel_i = min(self.menu_sel, len(self.menu_buttons) - 1)
        for bi, b in enumerate(self.menu_buttons):
            if bi == sel_i:
                # клавиатурный курсор меню — золотая рамка вокруг кнопки
                pygame.draw.rect(s, GOLD_L, b.rect.inflate(8, 8), 2,
                                 border_radius=14)
            b.draw(s, self.mouse, self.fonts)
            txt = None
            if b.action == "daily":
                rec = self.records.get("daily")
                txt = ("рекорд дня: {} {} · {}".format(
                            rec["moves"], plural_moves(rec["moves"]),
                            fmt_time(rec["time"]))
                       if rec and rec.get("date") == today
                       else "новая задача ежедневно")
            elif isinstance(b.action, tuple):
                rec = self.records.get(b.action[1])
                txt = "рекорд: {} {} · {}".format(
                    rec["moves"], plural_moves(rec["moves"]),
                    fmt_time(rec["time"])) if rec else "рекорда пока нет"
            elif b.action == "campaign":
                stars = sum(self.camp["stars"])
                txt = "звёзды: {} / {}".format(stars, 3 * len(CAMPAIGN_LEVELS))
            if txt:
                # подпись центрируется под кнопкой, а центры соседей отстоят
                # на 224 px (w=200 + gap=24): сумма половин ширин двух соседних
                # подписей не должна превышать шаг. Кап 212 px гарантирует
                # зазор даже для двух максимально длинных подписей; вместо
                # уродливых точек жертвуем временем (ходы — главная метрика)
                if self.fonts(15, txt, SUB).get_width() > 212:
                    txt = txt.rsplit(" · ", 1)[0]
                txt = _ellipsize(txt, 15, 212, self.fonts)   # страховка
                self._ctxt(s, 15, txt, SUB,
                           (b.rect.centerx, b.rect.bottom + 20))

        box = pygame.Rect(W // 2 - 390, 566, 780, 232)
        pygame.draw.rect(s, (26, 32, 42), box, border_radius=14)
        pygame.draw.rect(s, CELL_LN, box, 2, border_radius=14)
        self._ctxt(s, 22, "Как играть", GOLD_L, (W // 2, 592), bold=True)
        lines = [
            "1. Кликни по золотой шестерёнке у пустой клетки — она перекатится в неё.",
            "2. Шестерёнки в одном ряду с пустой клеткой сдвигаются всем рядом сразу.",
            "3. Серые шестерёнки с винтами закреплены намертво — их не сдвинуть.",
            "4. Собери непрерывную цепь от мотора до выхода с маховиком.",
            "5. Пунктирные контуры — где шестерёнки должны стоять в итоге ({}).".format(
                self._bind_name("ghost", "G")),
            "6. Цепь замкнётся — и механизм закрутится: маховик, поршень, лампа!",
        ]
        for i, line in enumerate(lines):
            img = self.fonts(18, line, TEXT)
            s.blit(img, (W // 2 - 368, 612 + i * 31))
        st = self.data.get("stats", {})
        stat_line = _ellipsize(
            "Очки: {}   ·   Уровней начато: {}   ·   Побед: {}".format(
                self.data.get("score", 0), st.get("games", 0), st.get("wins", 0)),
            15, W - 40, self.fonts)   # счёт из рук может быть гигантским
        self._ctxt(s, 15, stat_line, SUB, (W // 2, H - 50))
        cont = self._bind_name("continue")
        cont_seg = "{} — продолжить · ".format(cont) if cont else ""
        self._ctxt(s, 16, "←→ — выбор · Enter — старт · " + cont_seg +
                          "Esc — меню · настройка клавиш — в «Управлении»",
                   SUB, (W // 2, H - 26))

    # ------------------------------------------------- экран настроек управления
    def _open_settings(self):
        """Вход на экран настроек: пересобираем строки и сбрасываем захват."""
        self.state = "settings"
        self.flash = None
        self.sett_capture = None
        self.sett_sel = 0
        self.sett_buttons = [
            Button((W // 2 - 350, H - 96, 225, 48), "Сбросить", "kb_reset", 18),
            Button((W // 2 - 112, H - 96, 225, 48), "Меню (Esc)", "menu", 18),
        ]
        self._make_sett_rows()

    def _make_sett_rows(self):
        """Геометрия строк привязок (7 действий, шрифт 20)."""
        self.sett_rows = []
        top, rh = 190, 64
        for i in range(len(KEYBIND_LABELS)):
            self.sett_rows.append(pygame.Rect(W // 2 - 380, top + i * rh,
                                              760, rh - 10))

    def _start_capture(self):
        """Клик/Enter на строке: начать прослушивание новой клавиши."""
        if 0 <= self.sett_sel < len(KEYBIND_LABELS):
            self.sett_capture = KEYBIND_LABELS[self.sett_sel][0]
            self.snd.click()

    def _settings_key(self, e):
        """Клавиатура экрана настроек: навигация, захват клавиши, сброс."""
        if self.sett_capture is not None:
            # ожидаем любую клавишу, кроме Esc (Esc — отмена захвата);
            # Shift/альт сами по себе не назначаем — они модификаторы
            if e.key in (pygame.K_LSHIFT, pygame.K_RSHIFT,
                         pygame.K_LALT, pygame.K_RALT,
                         pygame.K_LCTRL, pygame.K_RCTRL,
                         pygame.K_ESCAPE):
                if e.key == pygame.K_ESCAPE:
                    self.sett_capture = None
                    self.snd.click()
                return
            # Del — отвязать клавишу: действие останется без горячей клавиши
            if e.key == pygame.K_DELETE:
                b = self.keybinds.get(self.sett_capture) or {}
                b["key"], b["uni"] = 0, ""
                self.keybinds[self.sett_capture] = b
                self.sett_capture = None
                # key=0 сохраняем: это факт отвязки (иначе после перезапуска
                # действие вернулось бы к дефолту); дефолтный код не хранится —
                # сравниваем только код: uni зависит от раскладки захвата
                self.data["keybinds"] = {
                    act: dict(bd) for act, bd in self.keybinds.items()
                    if bd["key"] == 0 or act not in KEYBIND_DEFS
                    or bd["key"] != KEYBIND_DEFS[act][0]}
                save_records(self.data)
                self._refresh_tool_chips()
                self.snd.click()
                return
            # фиксированные клавиши не назначаются: они перехватываются
            # раньше действий (стрелки/Enter — навигация доски, F11 — экран),
            # и мёртвая привязка только путала бы
            if e.key in FIXED_KEYS:
                self.snd.deny()
                return
            # запрет дубликатов: клавиша уже занята другим действием
            u = (getattr(e, "unicode", "") or "")
            u_low = u.lower()
            for act, b in self.keybinds.items():
                if act == self.sett_capture:
                    continue
                if b["key"] and b["key"] == e.key:
                    self.snd.deny()
                    return
                ouni = (b.get("uni") or "").lower()
                if u_low and ouni and ouni == u_low:
                    self.snd.deny()
                    return
            self.keybinds[self.sett_capture] = {"key": e.key, "uni": u}
            self.sett_capture = None
            # дефолтный код не хранится: uni зависит от раскладки захвата,
            # а работает код клавиши (юникод-совпадение проверяется отдельно)
            self.data["keybinds"] = {
                act: dict(b) for act, b in self.keybinds.items()
                if b["key"] == 0 or act not in KEYBIND_DEFS
                or b["key"] != KEYBIND_DEFS[act][0]}
            save_records(self.data)
            self._refresh_tool_chips()
            self.snd.click()
            return
        n = len(KEYBIND_LABELS)
        self.sett_sel = max(0, min(n - 1, self.sett_sel))
        moved = None
        if e.key in (pygame.K_LEFT, pygame.K_UP):
            moved = self.sett_sel - 1
        elif e.key in (pygame.K_RIGHT, pygame.K_DOWN):
            moved = self.sett_sel + 1
        elif e.key == pygame.K_HOME:
            moved = 0
        elif e.key == pygame.K_END:
            moved = n - 1
        if moved is not None:
            if 0 <= moved < n:
                self.sett_sel = moved
                self.snd.click()
            else:
                self.snd.deny()
        elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self._start_capture()
        else:
            act = self._bound_action(e)
            if act == "sound":
                self._action("sound")

    def _kb_reset(self):
        """Сброс всех привязок к дефолтам."""
        self.keybinds = default_keybinds()
        self.data["keybinds"] = {}
        save_records(self.data)
        self.sett_capture = None
        self._refresh_tool_chips()
        self.snd.click()

    def _draw_settings(self, s):
        self._ctxt(s, 40, "УПРАВЛЕНИЕ", GOLD_L, (W // 2, 84), bold=True,
                   shadow=True)
        self._ctxt(s, 17, "Нажми Enter на действии (или кликни по строке), "
                          "затем нажми новую клавишу. Esc — отмена.",
                   SUB, (W // 2, 130))
        self._ctxt(s, 15, "Стрелки — курсор · Shift+стрелка — сдвиг "
                          "шестерёнки · Enter — сдвиг по стрелке "
                          "(фиксированы, не назначаются)",
                   SUB, (W // 2, 158))
        # строки привязок
        for i, (act, label) in enumerate(KEYBIND_LABELS):
            rect = self.sett_rows[i]
            hov = rect.collidepoint(self.mouse)
            body = BTN_H if (hov or i == self.sett_sel) else (30, 36, 46)
            pygame.draw.rect(s, body, rect, border_radius=12)
            pygame.draw.rect(s, CELL_LN, rect, 2, border_radius=12)
            if i == self.sett_sel and self.sett_capture is None:
                pygame.draw.rect(s, GOLD_L, rect.inflate(8, 8), 2,
                                 border_radius=16)
            # подпись строки — от левого края строки с постоянным отступом,
            # а не по центру левой зоны (вылезала влево за границы строки)
            img = self.fonts(20, label, TEXT, True)
            s.blit(img, img.get_rect(midleft=(rect.left + 24, rect.centery)))
            if self.sett_capture == act:
                keytxt = "нажми клавишу…"
                col = GOLD_L
            else:
                b = self.keybinds.get(act) or {}
                keytxt = key_name(b.get("key", 0), b.get("uni") or "")
                col = GOLD_L
            img = self.fonts(20, keytxt, col, True)
            s.blit(img, img.get_rect(midright=(rect.right - 24,
                                               rect.centery)))
        self._ctxt(s, 15, "Del на строке захвата — отвязать клавишу · "
                          "«Сбросить» — вернуть все дефолты",
                   SUB, (W // 2, H - 130))
        for b in self.sett_buttons:
            b.draw(s, self.mouse, self.fonts)
        self._draw_flash(s)

    # ----------------------------------------------------- экран кампании
    def _campaign_cards(self):
        """Прямоугольники карточек уровней кампании (4 колонки × 3 ряда)."""
        cw, ch, gap = 250, 168, 22
        cols = 4
        x0 = (W - cols * cw - (cols - 1) * gap) // 2
        y0 = 176
        cards = []
        for i in range(len(CAMPAIGN_LEVELS)):
            r, c = divmod(i, cols)
            rect = pygame.Rect(x0 + c * (cw + gap), y0 + r * (ch + 22), cw, ch)
            cards.append(dict(rect=rect, idx=i,
                              locked=i >= self.camp["unlocked"]))
        return cards

    def _draw_campaign(self, s):
        self._ctxt(s, 40, "КАМПАНИЯ", GOLD_L, (W // 2, 84), bold=True, shadow=True)
        stars = sum(self.camp["stars"])
        done = sum(1 for x in self.camp["best"] if x is not None)
        hdr = "Звёзды: {} / {}   ·   Машин собрано: {} из {}   ·   Очки: {}".format(
            stars, 3 * len(CAMPAIGN_LEVELS), done, len(CAMPAIGN_LEVELS),
            self.data.get("score", 0))
        self._ctxt(s, 18, _ellipsize(hdr, 18, W - 60, self.fonts),
                   SUB, (W // 2, 128))
        sel = min(self.camp_sel, self.camp["unlocked"] - 1)
        for card in self.camp_cards:
            rect, i, locked = card["rect"], card["idx"], card["locked"]
            lv = CAMPAIGN_LEVELS[i]
            hov = not locked and rect.collidepoint(self.mouse)
            body = (BTN_H if hov else (48, 56, 72)) if not locked \
                else (30, 35, 44)
            pygame.draw.rect(s, body, rect, border_radius=14)
            pygame.draw.rect(s, STEEL_D if not locked else CELL_LN,
                             rect, 2, border_radius=14)
            if i == sel and not locked:
                pygame.draw.rect(s, GOLD_L, rect.inflate(8, 8), 3,
                                 border_radius=18)
            if locked:
                # замо́к
                lx, ly = rect.centerx, rect.centery - 6
                pygame.draw.rect(s, SUB, (lx - 17, ly - 2, 34, 27),
                                 border_radius=5)
                pygame.draw.arc(s, SUB, (lx - 11, ly - 21, 22, 26),
                                0, math.pi, 3)
                self._ctxt(s, 16, "Уровень {}".format(i + 1),
                           (110, 118, 130), (rect.centerx, ly + 40))
                self._ctxt(s, 15, "закрыто", (90, 98, 110),
                           (rect.centerx, rect.bottom - 24))
                continue
            self._ctxt(s, 16, "УРОВЕНЬ {}".format(i + 1), SUB,
                       (rect.centerx, rect.top + 24))
            self._ctxt(s, 21, lv["name"],
                       GOLD_L if self.camp["stars"][i] else TEXT,
                       (rect.centerx, rect.top + 52), bold=True)
            self._ctxt(s, 15, "{}×{} · закреплено: {}".format(
                lv["n"], lv["n"], lv["fixed"]), SUB,
                (rect.centerx, rect.top + 80))
            for k in range(3):
                col = GOLD_L if k < self.camp["stars"][i] else (66, 74, 88)
                draw_star(s, (rect.centerx - 34 + k * 34, rect.top + 112),
                          11, col)
            best = self.camp["best"][i]
            line = "лучшее: {} {}".format(best, plural_moves(best)) \
                if best is not None else "не пройден"
            self._ctxt(s, 15, line, TEXT if best is not None else (120, 128, 140),
                       (rect.centerx, rect.bottom - 22))
        for b in self.camp_buttons:
            b.draw(s, self.mouse, self.fonts)
        self._draw_flash(s)
        snd = self._bind_name("sound")
        snd_seg = "{} — звук · ".format(snd) if snd else ""
        self._ctxt(s, 15, "←→↑↓ — выбор · Enter — играть · 1–9, 0 — уровень · "
                          + snd_seg + "Esc — меню", SUB, (W // 2, 822))

    def _draw_play(self, s):
        now = _time.time()
        jx = jy = 0
        if self.shake > 0:
            jx = 6 * self.shake * math.sin(now * 67)
            jy = 4 * self.shake * math.sin(now * 53 + 1)
        ox, oy = self.bx + jx, self.by + jy
        self._draw_board(s, ox, oy)
        self._draw_machinery(s, ox, oy, now)
        self._draw_gears(s, ox, oy, now)
        self._draw_smoke(s)
        for sp in self.sparks:
            k = max(0.0, sp["life"] / sp["life0"])
            r = max(1, int(sp["r"] * (0.5 + k)))
            pygame.draw.circle(s, sp["col"], (int(sp["x"]), int(sp["y"])), r)
        self._draw_hover(s, ox, oy)
        self._draw_kb_cursor(s, ox, oy)
        self._draw_hud(s)
        if self.state == "play":
            self._ctxt(s, 18,
                       "Цель: собери непрерывную цепь от МОТОРА до ВЫХОДА"
                       "   ·   3 звезды: ≤{} ходов".format(
                           STAR_PAR[self.diff][0]),
                       SUB, (int(self.bx + self.n * CELL / 2), self.by - 26))
            for b in self.tool_buttons:
                b.draw(s, self.mouse, self.fonts)
            if self.hint:
                a = 0.5 + 0.5 * math.sin(now * 9)
                rect = pygame.Rect(int(ox + self.hint["cell"][1] * CELL) + 3,
                                   int(oy + self.hint["cell"][0] * CELL) + 3,
                                   CELL - 6, CELL - 6)
                pygame.draw.rect(s, GOLD_L, rect, max(2, int(2 + 3 * a)),
                                 border_radius=12)
                # стрелка направления — как при наведении: подсказка показывает
                # не только какую шестерёнку, но и куда её катить; направление
                # берём из решателя, а не из find_slide (он может выбрать
                # другой сдвиг той же клетки)
                self._draw_move_arrow(s, ox, oy, self.hint["cell"],
                                      self.hint.get("dir"))
        self._draw_flash(s)

    def _draw_board(self, s, ox, oy):
        n = self.n
        pr = pygame.Rect(int(ox) - 16, int(oy) - 16, n * CELL + 32, n * CELL + 32)
        # мягкая тень под плитой
        shadow = pygame.Surface((pr.width + 4, pr.height + 4), pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 35), shadow.get_rect(), border_radius=18)
        s.blit(shadow, (pr.left - 2, pr.top - 2))
        pygame.draw.rect(s, PLATE, pr, border_radius=18)
        pygame.draw.rect(s, PLATE_D, pr, 4, border_radius=18)
        # тонкая фаска: светлая линия сверху-слева, тёмная снизу-справа
        pygame.draw.line(s, CELL_LN, (pr.left + 14, pr.top + 2),
                         (pr.right - 14, pr.top + 2), 2)
        pygame.draw.line(s, CELL_LN, (pr.left + 2, pr.top + 14),
                         (pr.left + 2, pr.bottom - 14), 2)
        pygame.draw.line(s, PLATE_D, (pr.left + 14, pr.bottom - 2),
                         (pr.right - 14, pr.bottom - 2), 2)
        pygame.draw.line(s, PLATE_D, (pr.right - 2, pr.top + 14),
                         (pr.right - 2, pr.bottom - 14), 2)
        for cx, cy in ((pr.left + 20, pr.top + 20), (pr.right - 20, pr.top + 20),
                       (pr.left + 20, pr.bottom - 20), (pr.right - 20, pr.bottom - 20)):
            pygame.draw.circle(s, STEEL_D, (cx, cy), 7)
            pygame.draw.circle(s, SCREW, (cx, cy), 4)
            pygame.draw.line(s, (40, 46, 54), (cx - 4, cy - 3), (cx + 4, cy + 3), 2)
        for r in range(n):
            for c in range(n):
                rect = pygame.Rect(int(ox + c * CELL) + 3, int(oy + r * CELL) + 3,
                                   CELL - 6, CELL - 6)
                if self.grid.get((r, c)) is None:
                    pygame.draw.rect(s, HOLE, rect, border_radius=12)
                    pygame.draw.rect(s, HOLE_IN, rect.inflate(-14, -14), border_radius=9)
                else:
                    pygame.draw.rect(s, CELL_BG, rect, border_radius=12)
                pygame.draw.rect(s, CELL_LN, rect, 2, border_radius=12)

    def _draw_machinery(self, s, ox, oy, now):
        n = self.n
        spin = self.state == "win"
        # ------- ВЫХОД: ремень, шкив, маховик, поршень, лампа
        tx = ox + n * CELL
        ty = oy + CELL * 0.5
        fx, fy = self.fly_pos
        R = self.fly_R
        x0, x1 = tx + 4, fx - R + 6
        if x1 > x0 + 8:
            # тёмно-резиновый, но видимая на фоне лента (23,27,35 сливалась с фоном
            # — в покое механизм выглядел оборванным)
            for yy in (ty - 11, ty + 11):
                pygame.draw.line(s, (54, 62, 76), (x0, yy), (x1, yy), 7)
                pygame.draw.line(s, (35, 41, 51), (x0, yy - 3), (x1, yy - 3), 1)
            if spin:
                step = 24
                xx = x0 + (self.fw_angle * 1.4) % step
                while xx < x1:
                    for yy in (ty - 11, ty + 11):
                        pygame.draw.line(s, (96, 106, 120),
                                         (xx, yy - 3), (xx + 7, yy + 3), 3)
                    xx += step
            pygame.draw.circle(s, STEEL_D, (int(tx + 2), int(ty)), 15)
            pygame.draw.circle(s, STEEL, (int(tx + 2), int(ty)), 8)
        # маховик
        pygame.draw.circle(s, STEEL_O, (int(fx), int(fy)), R + 6)
        pygame.draw.circle(s, STEEL_D, (int(fx), int(fy)), R)
        pygame.draw.circle(s, STEEL, (int(fx), int(fy)), R - 14)
        a = math.radians(self.fw_angle)
        for i in range(6):
            sa = a + i * math.pi / 3
            x2, y2 = pol(fx, fy, R - 16, sa)
            pygame.draw.line(s, STEEL_D, (int(fx), int(fy)), (int(x2), int(y2)), 7)
        pygame.draw.circle(s, STEEL_D, (int(fx), int(fy)), 16)
        pygame.draw.circle(s, HOLE, (int(fx), int(fy)), 6)
        # поршень
        crank = pol(fx, fy, R * 0.55, a + math.pi / 2)
        y_top = fy + R + 22
        py_head = y_top + 26 + 18 * math.sin(a)
        pygame.draw.line(s, STEEL_D, (int(crank[0]), int(crank[1])), (int(fx), int(py_head)), 6)
        pygame.draw.rect(s, PLATE_D, (int(fx) - 20, int(y_top) + 14, 40, 52), border_radius=6)
        pygame.draw.rect(s, CELL_LN, (int(fx) - 20, int(y_top) + 14, 40, 52), 2, border_radius=6)
        pygame.draw.rect(s, STEEL, (int(fx) - 15, int(py_head), 30, 12), border_radius=3)
        # лампа-индикатор "ВЫХОД" (панель справа сверху)
        lamp_x, lamp_y = W - 92, 112
        pygame.draw.line(s, CELL_LN, (int(fx + 30), int(fy - R - 10)),
                         (lamp_x, lamp_y - 14), 2)
        tag = pygame.Surface((152, 128), pygame.SRCALPHA)
        pygame.draw.rect(tag, (16, 21, 30, 195), tag.get_rect(), border_radius=12)
        pygame.draw.rect(tag, (70, 80, 96, 160), tag.get_rect(), 1, border_radius=12)
        s.blit(tag, (lamp_x - 76, 62))
        col = GREEN if spin else RED
        # мягкий пульсирующий ореол (прекомпилированный градиент)
        glow_img = self.glow_ok if spin else self.glow_no
        pulse = 0.5 + 0.5 * math.sin(now * (6 if spin else 2))
        glow_img.set_alpha(int(90 + 120 * pulse))
        s.blit(glow_img, glow_img.get_rect(center=(lamp_x, lamp_y)))
        pygame.draw.circle(s, col, (lamp_x, lamp_y), 11)
        pygame.draw.circle(s, STEEL_O, (lamp_x, lamp_y), 11, 2)
        self._ctxt(s, 20, "ВЫХОД", TEXT, (lamp_x, lamp_y - 32), bold=True, shadow=True)
        status = "цепь замкнута!" if spin else "цепь разомкнута"
        self._ctxt(s, 16, status, GREEN if spin else SUB, (lamp_x, lamp_y + 28))
        total = max(1, self.chain_goal)
        frac = 1.0 if spin else min(1.0, self.chain_progress / total)
        shown = self.chain_goal if spin else self.chain_progress
        self._ctxt(s, 15, "Цепь: {} / {}".format(shown, total), SUB, (lamp_x, lamp_y + 46))
        bar = pygame.Rect(lamp_x - 60, lamp_y + 56, 120, 8)
        pygame.draw.rect(s, HOLE, bar, border_radius=4)
        if frac > 0:
            fill = bar.copy()
            fill.width = max(6, int(bar.width * frac))
            pygame.draw.rect(s, GREEN if spin else GOLD, fill, border_radius=4)
        # ------- МОТОР
        dx = ox + CELL * 0.5
        dy = oy + (n - 1) * CELL + CELL * 0.5
        vib = math.sin(now * 40) * 2 if spin else 0
        bx0 = dx - 98 + vib
        pygame.draw.rect(s, PLATE_D, (int(bx0), int(dy - 32 + vib * 0.5), 64, 64), border_radius=8)
        pygame.draw.rect(s, CELL_LN, (int(bx0), int(dy - 32 + vib * 0.5), 64, 64), 2, border_radius=8)
        for i in range(3):
            yy = dy - 20 + i * 16 + vib * 0.5
            pygame.draw.line(s, CELL_LN, (bx0 + 10, yy), (bx0 + 54, yy), 3)
        pygame.draw.line(s, STEEL_D, (int(bx0 + 64), int(dy)), (int(dx + 6), int(dy)), 10)
        # подпись — в зазоре под доской (центр зазора: dy + 69), иначе
        # наезжает на нижнюю рамку доски
        self._ctxt(s, 16, "МОТОР", SUB, (bx0 + 32, dy + 69))

    def _draw_smoke(self, s):
        c1, c2 = (112, 120, 132), (44, 50, 60)
        for pf in self.puffs:
            k = min(1.0, pf["t"] / pf["life"])
            r = int(pf["r0"] * (1.0 + 2.0 * k))
            col = tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3))
            pygame.draw.circle(s, col, (int(pf["x"]), int(pf["y"])), r)

    def _draw_gears(self, s, ox, oy, now):
        k = 1.0
        offs = {}
        if self.anim:
            k = ease_out(min(1.0, self.anim["t"] / self.anim["dur"]))
            for src, dst in self.anim["pairs"]:
                offs[dst] = ((src[1] - dst[1]) * CELL * (1 - k),
                             (src[0] - dst[0]) * CELL * (1 - k))
        # призрачные контуры: где шестерёнки должны стоять в сборке
        if self.show_ghost and self.state == "play":
            for p, v in self.solved_grid.items():
                if v == "gear" and self.grid.get(p) is None:
                    gx = ox + p[1] * CELL + CELL / 2
                    gy = oy + p[0] * CELL + CELL / 2
                    s.blit(self.ghost_img,
                           self.ghost_img.get_rect(center=(int(gx), int(gy))))
        # тени
        for p, v in self.grid.items():
            if v not in PASSABLE:
                continue
            dx, dy = offs.get(p, (0, 0))
            cx = ox + p[1] * CELL + CELL / 2 + dx
            cy = oy + p[0] * CELL + CELL / 2 + dy
            s.blit(self.shadow, self.shadow.get_rect(center=(cx + 3, cy + 6)))
        # шестерёнки
        for p, v in self.grid.items():
            if v not in PASSABLE:
                continue
            dx, dy = offs.get(p, (0, 0))
            cx = ox + p[1] * CELL + CELL / 2 + dx
            cy = oy + p[0] * CELL + CELL / 2 + dy
            ang = self.angles.get(p, 0.0)
            if v == "driver" and self.state == "play":
                ang = 10 * math.sin(now * 3)
            if self.anim:
                sign = self.anim["roll_map"].get(p)
                if sign:
                    ang += sign * ROLL_DEG * k          # шестерёнка перекатывается
            img = self._gear_img(v)
            rot = pygame.transform.rotate(img, ang)
            s.blit(rot, rot.get_rect(center=(int(cx), int(cy))))
        # подсветка работающей цепи
        if self.chain:
            self.ring.set_alpha(int(110 + 40 * math.sin(now * 4)))
            for p in self.chain:
                cx = ox + p[1] * CELL + CELL / 2
                cy = oy + p[0] * CELL + CELL / 2
                s.blit(self.ring, self.ring.get_rect(center=(int(cx), int(cy))))

    def _gear_img(self, v):
        img = self.gear_cache.get(v)
        if img is None:
            style = {"gear": GOLD_STYLE, "fixed": STEEL_STYLE,
                     "driver": DRIVER_STYLE, "target": TARGET_STYLE}[v]
            img = make_gear(GEAR_R, style, GEAR_TEETH)
            self.gear_cache[v] = img
        return img

    def _draw_move_arrow(self, s, ox, oy, cell, direction=None):
        """Стрелка от шестерёнки к клетке, куда она перекатится.

        direction (dr, dc) — точное направление сдвига (подсказка решателя);
        без него берётся кратчайший сдвиг, как при наведении мышью.
        """
        pairs = find_slide(self.grid, self.n, cell, direction)
        if not pairs:
            pairs = find_slide(self.grid, self.n, cell)
        if not pairs:
            return
        src, dst = pairs[-1]
        sx = ox + src[1] * CELL + CELL / 2
        sy = oy + src[0] * CELL + CELL / 2
        ux, uy = dst[1] - src[1], dst[0] - src[0]
        L = math.hypot(ux, uy)
        ux, uy = ux / L, uy / L
        x1, y1 = sx + ux * 58, sy + uy * 58
        x2, y2 = sx + ux * 92, sy + uy * 92
        pygame.draw.line(s, GOLD_L, (x1, y1), (x2, y2), 3)
        a = math.atan2(uy, ux)
        for da in (math.radians(150), -math.radians(150)):
            wx, wy = pol(x2, y2, 11, a + da)
            pygame.draw.line(s, GOLD_L, (x2, y2), (wx, wy), 3)

    def _click_direction(self, pos, cell):
        """Направление сдвига по точке внутри клетки: верх/низ/лево/право
        от центра — та же логика, что у клика мышью (для превью hover)."""
        cx = self.bx + cell[1] * CELL + CELL / 2
        cy = self.by + cell[0] * CELL + CELL / 2
        dx, dy = pos[0] - cx, pos[1] - cy
        if dx == 0 and dy == 0:
            return None
        if abs(dy) >= abs(dx):
            return (1, 0) if dy > 0 else (-1, 0)
        return (0, 1) if dx > 0 else (0, -1)

    def _draw_hover(self, s, ox, oy):
        if self.state != "play" or self.anim:
            return
        cell = self._cell_at(self.mouse)
        if not cell or self.grid.get(cell) != "gear":
            return
        # превью того сдвига, который произойдёт при клике здесь:
        # направление — по половине клетки под курсором
        direction = self._click_direction(self.mouse, cell)
        pairs = find_slide(self.grid, self.n, cell, direction)
        if not pairs:
            pairs = find_slide(self.grid, self.n, cell)
        if not pairs:
            return
        # подсвечиваем весь сдвигаемый ряд
        for src, _dst in pairs:
            rect = pygame.Rect(int(ox + src[1] * CELL) + 4, int(oy + src[0] * CELL) + 4,
                               CELL - 8, CELL - 8)
            pygame.draw.rect(s, GOLD_L, rect, 3, border_radius=10)
        # стрелка от выбранной шестерёнки к пустой клетке
        self._draw_move_arrow(s, ox, oy, cell, direction)

    def _draw_kb_cursor(self, s, ox, oy):
        """Клавиатурный курсор: уголки по краям клетки (отличается от
        сплошной рамки наведения мышью, чтобы оба вида ввода были различимы)."""
        if self.state != "play" or self.kb_cursor is None or self.anim:
            return
        r, c = self.kb_cursor
        if not (0 <= r < self.n and 0 <= c < self.n):
            return
        rect = pygame.Rect(int(ox + c * CELL) + 2, int(oy + r * CELL) + 2,
                           CELL - 4, CELL - 4)
        L = 16
        for x, y, dx, dy in ((rect.left, rect.top, 1, 1),
                             (rect.right, rect.top, -1, 1),
                             (rect.left, rect.bottom, 1, -1),
                             (rect.right, rect.bottom, -1, -1)):
            pygame.draw.line(s, GOLD_L, (x, y), (x + dx * L, y), 3)
            pygame.draw.line(s, GOLD_L, (x, y), (x, y + dy * L), 3)
        # если под курсором золотая шестерёнка — показать стрелку сдвига
        # в направлении последней стрелки: её сделает Shift+стрелка
        # (или Enter). Курсор-уголки — только навигация.
        if self.grid.get(self.kb_cursor) == "gear":
            self._draw_move_arrow(s, ox, oy, self.kb_cursor, self.kb_dir)

    def _draw_flash(self, s):
        if not self.flash:
            return
        f = self.flash
        a = max(0.0, f["t"] / f["life"])
        pygame.draw.rect(s, f["col"], f["rect"], max(2, int(2 + 3 * a)),
                         border_radius=f["radius"])

    def _draw_hud(self, s):
        pygame.draw.rect(s, (24, 29, 38), (0, 0, W, HUD_H))
        pygame.draw.line(s, CELL_LN, (0, HUD_H), (W, HUD_H), 2)
        # слева двухэтажная колонка: логотип, под ним — контекст партии
        # (метка под логотипом не конкурирует со счётчиками за ширину и
        # никогда не обрезается даже для самого длинного имени уровня)
        img = self.fonts(28, "ШЕСТЕРЁНКИ", GOLD_L, True)
        s.blit(img, (16, 8))
        if self.state == "win":
            elapsed = self.win_time
        else:
            elapsed = _time.time() - self.t0
        stats = "Ходы: {}   Время: {}".format(self.moves, fmt_time(elapsed))
        # страховка: счётчики не должны наезжать на кнопки справа и колонку
        # слева (рекордно длинная строка) — обрезаем с "…" до доступной ширины
        stats_max = 2 * min((W // 2) - (16 + img.get_width() + 14),
                            (W - 336) - 12 - (W // 2))
        stats = _ellipsize(stats, 22, stats_max, self.fonts)
        img_stats = self.fonts(22, stats, TEXT)
        s.blit(img_stats, img_stats.get_rect(center=(W // 2, HUD_H // 2 - 2)))
        if self.state != "menu":
            if self.campaign_idx is not None:
                lab = "{}. {}".format(
                    self.campaign_idx + 1,
                    CAMPAIGN_LEVELS[self.campaign_idx]["name"])
            elif self.daily:
                lab = "Вызов дня"
            else:
                lab = DIFFS[self.diff]["label"]
            # до левого края счётчиков должен оставаться зазор от колонки слева
            lab = _ellipsize(lab, 15,
                             max(0, W // 2 - img_stats.get_width() // 2 - 32),
                             self.fonts)
            img2 = self.fonts(15, lab, SUB)
            s.blit(img2, (16, 41))
        for b in self.hud_buttons:
            b.draw(s, self.mouse, self.fonts)

    def _draw_win(self, s):
        banner = pygame.Surface((680, 200), pygame.SRCALPHA)
        pygame.draw.rect(banner, (16, 21, 30, 225), banner.get_rect(), border_radius=16)
        pygame.draw.rect(banner, (120, 132, 150, 130), banner.get_rect(), 2, border_radius=16)
        s.blit(banner, (W // 2 - 340, H - 248))
        if self.campaign_idx is not None:
            i = self.campaign_idx
            if i == len(CAMPAIGN_LEVELS) - 1:
                title = "КАМПАНИЯ ПРОЙДЕНА!"
            else:
                title = "УРОВЕНЬ {} ПРОЙДЕН!".format(i + 1)
        else:
            title = "МЕХАНИЗМ ЗАПУЩЕН!"
        self._ctxt(s, 34, title, GOLD_L, (W // 2, H - 208), bold=True, shadow=True)
        for i in range(3):
            col = GOLD_L if i < self.win_stars else (74, 82, 96)
            draw_star(s, (W // 2 - 46 + i * 46, H - 176), 15, col)
        # нулевой бонус (перепройденный уровень кампании) не показываем
        if self.win_score > 0:
            stats = "Ходов: {}   ·   Время: {}   ·   +{} {}".format(
                self.win_moves, fmt_time(self.win_time), self.win_score,
                plural_points(self.win_score))
        else:
            stats = "Ходов: {}   ·   Время: {}".format(
                self.win_moves, fmt_time(self.win_time))
        self._ctxt(s, 20, stats, TEXT, (W // 2, H - 148))
        par_hint = ""
        if self.win_stars < 3:
            par_hint = "   ·   до 3 звёзд: ≤{} ходов".format(
                STAR_PAR[self.diff][0])
        if self.campaign_idx is not None:
            total = sum(self.camp["stars"])
            if self.camp_prev_stars and self.win_stars > self.camp_prev_stars:
                extra = "Звёзды улучшены: {} → {}".format(
                    self.camp_prev_stars, self.win_stars)
            elif self.camp_new_unlock:
                extra = "Открыт уровень {}!".format(self.campaign_idx + 2)
            elif self.camp_next is None:
                extra = "Все механизмы собраны — кампания завершена!"
            else:
                extra = "Уровень уже был пройден — улучшайте звёзды!"
            self._ctxt(s, 17, "{}   ·   Звёзд: {} / {}".format(
                extra, total, 3 * len(CAMPAIGN_LEVELS)), GREEN,
                (W // 2, H - 124))
        elif self.new_record:
            self._ctxt(s, 17, "НОВЫЙ РЕКОРД!{}".format(par_hint),
                       GREEN, (W // 2, H - 124), bold=True)
        else:
            rec = self.records.get("daily" if self.daily else self.diff)
            if rec:
                self._ctxt(s, 16, "Рекорд: {} {} · {}{}".format(
                    rec["moves"], plural_moves(rec["moves"]),
                    fmt_time(rec["time"]), par_hint),
                    SUB, (W // 2, H - 124))
        for b in self.win_buttons:
            b.draw(s, self.mouse, self.fonts)
