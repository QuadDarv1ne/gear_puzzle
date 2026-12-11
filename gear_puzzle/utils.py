# -*- coding: utf-8 -*-
"""Вспомогательные функции и работа с файлом рекордов/настроек."""

import json
import math
import os
import time as _time

import pygame

from .config import (CAMPAIGN_LEVELS, DIFFS, KEYBIND_DEFS, RECORDS_PATH,
                     SCORE_BASE, STAR_PAR)


def pol(cx, cy, r, a):
    return (cx + r * math.cos(a), cy + r * math.sin(a))


def ease_out(t):
    return 1.0 - (1.0 - t) ** 3


def fmt_time(sec):
    # ограничиваем сверху: ширина строки времени в интерфейсе не растёт бесконечно
    # (партию можно оставить открытой на любой срок)
    sec = max(0, min(int(sec), 3599999))     # до 999:59:59
    if sec >= 6000:                          # от 100 минут — часы:минуты:секунды
        return "{}:{:02d}:{:02d}".format(sec // 3600, sec // 60 % 60, sec % 60)
    return "{}:{:02d}".format(sec // 60, sec % 60)


def _plural(n, one, few, many):
    """Русская форма существительного: 1 ход / 2 хода / 5 ходов, 21 ход."""
    n = abs(int(n)) % 100
    if 11 <= n <= 14:
        return many
    d = n % 10
    if d == 1:
        return one
    if 2 <= d <= 4:
        return few
    return many


def plural_moves(n):
    return _plural(n, "ход", "хода", "ходов")


def plural_points(n):
    return _plural(n, "очко", "очка", "очков")


def _valid_daily(x):
    """Привести "вызов дня" к валидной дате YYYY-MM-DD или None."""
    if not isinstance(x, str):
        return None
    if len(x) != 10 or x[4] != "-" or x[7] != "-":
        return None
    try:
        parsed = _time.strptime(x, "%Y-%m-%d")
        if _time.strftime("%Y-%m-%d", parsed) != x:
            return None
    except (OverflowError, ValueError):
        return None
    return x


def _int_or(x, default=0):
    """Безопасное целое >= 0 (файл records мог быть повреждён вручную)."""
    try:
        return max(0, int(x))
    except (TypeError, ValueError):
        return default


def _float01(x, default=0.5):
    """Громкость и др. доли 0..1 из файла настроек."""
    try:
        v = float(x)
        if v != v:                  # NaN
            return default
        return max(0.0, min(1.0, v))
    except (TypeError, ValueError):
        return default


def _norm_records(recs):
    """Выбросить битые записи рекордов: без ходов/времени или с мусором."""
    if not isinstance(recs, dict):
        return {}
    for k in list(recs):
        v = recs[k]
        if not isinstance(v, dict):
            recs.pop(k)
            continue
        try:
            # капы согласованы с fmt_time и шириной строк интерфейса:
            # рукотворные гигантские числа не должны ломать вёрстку
            v["moves"] = max(0, min(int(v["moves"]), 999999))
            v["time"] = max(0.0, min(float(v["time"]), 3599999.0))
        except (KeyError, TypeError, ValueError):
            recs.pop(k)
    return recs


def _norm_campaign(c):
    """Привести прогресс кампании к актуальному числу уровней."""
    def _int(x, default=None):
        try:
            if isinstance(x, bool):
                return default
            return int(x)
        except (TypeError, ValueError):
            return default
    n = len(CAMPAIGN_LEVELS)
    stars = [_int(s, 0) for s in (c.get("stars") or [])][:n]
    best = [_int(b) for b in (c.get("best") or [])][:n]
    c["stars"] = [max(0, min(3, s)) for s in stars] + [0] * max(0, n - len(stars))
    c["best"] = [None if b is None else max(0, b) for b in best] \
        + [None] * max(0, n - len(best))
    c["unlocked"] = max(1, min(n, _int(c.get("unlocked", 1), 1)))
    return c


def _norm_keybinds(kb):
    """Пользовательские привязки клавиш: только известные действия и
    целые коды клавиш; битые записи отбрасываются (вернутся дефолты).
    Запись с key=0 — осознанная отвязка действия, сохраняем её."""
    if not isinstance(kb, dict):
        return {}
    out = {}
    used_codes = set()
    used_unis = set()
    for act, def_pair in KEYBIND_DEFS.items():
        v = kb.get(act)
        if isinstance(v, dict):
            kcode = v.get("key")
            kuni = v.get("uni")
        else:
            kcode, kuni = v, None
        try:
            kcode = int(kcode)
        except (TypeError, ValueError):
            continue
        if kcode < 0:
            continue
        if kcode == 0:
            # отвязано пользователем (Del в настройках) — не возвращать дефолт
            out[act] = {"key": 0, "uni": ""}
            continue
        uni = kuni if isinstance(kuni, str) else ""
        uni_low = uni.lower()
        if kcode in used_codes or (uni_low and uni_low in used_unis):
            continue
        used_codes.add(kcode)
        if uni_low:
            used_unis.add(uni_low)
        out[act] = {"key": kcode, "uni": uni}
    return out


def load_records():
    """Рекорды и настройки (лежат рядом со скриптом)."""
    try:
        with open(RECORDS_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data["records"] = _norm_records(data.get("records"))
            data["sound"] = bool(data.get("sound", True))
            data["ghost"] = bool(data.get("ghost", True))
            if data.get("last_diff") not in DIFFS:
                data["last_diff"] = "normal"
            data["score"] = _int_or(data.get("score", 0))
            data["music_vol"] = _float01(data.get("music_vol", 0.5))
            st = data.get("stats")
            if not isinstance(st, dict):
                st = {}
            data["stats"] = {"games": _int_or(st.get("games")),
                             "wins": _int_or(st.get("wins"))}
            if not isinstance(data.get("campaign"), dict):
                data["campaign"] = {}    # список/строка в файле — не прогресс
            _norm_campaign(data["campaign"])
            data["keybinds"] = _norm_keybinds(data.get("keybinds"))
            if data.get("save") is not None and not save_continuable(data["save"]):
                data.pop("save", None)
                save_records(data)   # убрать битый save из файла на диске
            return data
    except Exception:
        pass
    return {"records": {}, "sound": True, "ghost": True, "score": 0,
            "music_vol": 0.5,
            "stats": {"games": 0, "wins": 0}, "last_diff": "normal",
            "keybinds": {},
            "campaign": _norm_campaign({})}


def default_keybinds():
    """Действие -> {"key": код, "uni": юникод} — дефолты из KEYBIND_DEFS."""
    return {act: {"key": code, "uni": uni}
            for act, (code, uni) in KEYBIND_DEFS.items()}


def key_name(code, uni=""):
    """Человекочитаемое имя клавиши для интерфейса настроек."""
    if code in (pygame.K_RETURN, pygame.K_KP_ENTER):
        return "Enter"
    if code == pygame.K_SPACE:
        return "Пробел"
    if code == pygame.K_ESCAPE:
        return "Esc"
    if code == pygame.K_LEFT:
        return "←"
    if code == pygame.K_RIGHT:
        return "→"
    if code == pygame.K_UP:
        return "↑"
    if code == pygame.K_DOWN:
        return "↓"
    if code == pygame.K_LSHIFT:
        return "Shift"
    if code == pygame.K_F11:
        return "F11"
    if code == pygame.K_DELETE:
        return "Del"
    if code == pygame.K_BACKSPACE:
        return "Backspace"
    if code == pygame.K_TAB:
        return "Tab"
    # нумпад: pygame.key.name возвращает "[1]"/"[+]" — показываем красиво
    name = pygame.key.name(code)
    if name.startswith("[") and name.endswith("]") and len(name) >= 3:
        return "Num {}".format(name[1:-1])
    # латинская буква: показать в верхнем регистре; pygame.key.name может
    # вернуть локализованное имя — тогда показываем юникод раскладки
    if len(name) == 1 and name.isascii() and name.isalpha():
        return name.upper()
    if uni:
        return uni.upper()
    return name


def save_records(data):
    try:
        tmp = RECORDS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, RECORDS_PATH)
    except Exception:
        pass


def calc_stars(diff, moves):
    """Звёзды за эффективность: ходы против "паритета" сложности."""
    p3, p2 = STAR_PAR[diff]
    if moves <= p3:
        return 3
    if moves <= p2:
        return 2
    return 1


def win_points(diff, moves, daily=False, campaign=False):
    """Очки за победу с результатом "moves".

    Свободная игра: база режима + 50 за звезду + бонус за экономию ходов.
    Вызов дня: база "daily" + те же надбавки.
    Кампания: 100 очков за звезду + бонус, без базы.
    Бонус за эффективность: 5 очков за каждый ход меньше трёхзвёздочного
    паритета, но не более 300.
    """
    stars = calc_stars(diff, moves)
    p3 = STAR_PAR[diff][0]
    eff = min(300, max(0, p3 - moves) * 5)
    if campaign:
        return stars * 100 + eff
    base = SCORE_BASE["daily" if daily else diff]
    return base + stars * 50 + eff


def _pack_cells(d):
    """Словарь {(r,c): v} → JSON-словарь с ключами "r,c"."""
    return {"{},{}".format(k[0], k[1]): v for k, v in d.items()}


def _unpack_cells(d):
    if not isinstance(d, dict):
        raise ValueError("битая сетка в сохранении")
    out = {}
    for k, v in d.items():
        parts = str(k).split(",")
        if len(parts) != 2:
            raise ValueError("битый ключ клетки: {!r}".format(k))
        out[(int(parts[0]), int(parts[1]))] = v
    return out


def neighbors4(p):
    r, c = p
    return ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1))


_GRID_VALS = frozenset((None, "gear", "fixed", "driver", "target"))


def _grid_blob_ok(blob, n):
    """Словарь "r,c" -> значение: n×n клеток в допустимых координатах."""
    if not isinstance(blob, dict) or len(blob) != n * n:
        return False
    coords = set()
    for k, v in blob.items():
        parts = str(k).split(",")
        if len(parts) != 2:
            return False
        try:
            r, c = int(parts[0]), int(parts[1])
        except (TypeError, ValueError):
            return False
        if not (0 <= r < n and 0 <= c < n):
            return False
        coords.add((r, c))
    return len(coords) == n * n


def save_continuable(sv):
    """Достаточно ли данных в автосохранении для кнопки «Продолжить»."""
    if not isinstance(sv, dict):
        return False
    n = sv.get("n")
    if not isinstance(n, int) or isinstance(n, bool) or n not in (4, 5, 6):
        return False
    for key in ("grid", "solved", "angles"):
        blob = sv.get(key)
        if not _grid_blob_ok(blob, n):
            return False
        if key == "angles":
            for v in blob.values():
                try:
                    angle = float(v)
                except (TypeError, ValueError, OverflowError):
                    return False
                if not math.isfinite(angle):
                    return False
    for blob in (sv["grid"], sv["solved"]):
        vals = set(blob.values())
        if sum(v == "driver" for v in blob.values()) != 1 \
                or sum(v == "target" for v in blob.values()) != 1:
            return False
        if not all(v in _GRID_VALS for v in vals):
            return False
    if sv.get("daily") is not None and _valid_daily(sv["daily"]) is None:
        return False
    if sv.get("diff") not in (None, "easy", "normal", "hard"):
        return False
    for key in ("moves", "elapsed"):
        value = sv.get(key)
        if value is None:
            continue
        if isinstance(value, bool):
            return False
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return False
        if not math.isfinite(number) or number < 0:
            return False
    camp = sv.get("campaign")
    if camp is not None:
        if not isinstance(camp, int) or isinstance(camp, bool):
            return False
        if not 0 <= camp < len(CAMPAIGN_LEVELS):
            return False
    return True
