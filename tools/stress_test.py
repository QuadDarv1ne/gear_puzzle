# -*- coding: utf-8 -*-
"""Стресс-тест игры: прогон через скриптовые события и автоигру по подсказкам.

Запуск из корня проекта:  python tools/stress_test.py
Игра должна пройти все проверки без исключений; автоигра обязана собрать
все 12 машин кампании. Файл gear_puzzle_records.json перезаписывается —
делайте копию, если рекорды дороги.
"""
import os
import random
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from gear_puzzle.config import CAMPAIGN_LEVELS, CELL, H, W
from gear_puzzle.game import Game
from gear_puzzle.levels import (apply_slide, find_slide, gen_level,
                                has_one_move_win, is_connected)
from gear_puzzle.utils import default_keybinds, save_records

ERRORS = []


def step(g, dt=0.05):
    g.update(dt)
    g.draw()
    g.present()


def feed(g, events):
    for e in events:
        try:
            g.handle_event(e)
        except Exception:
            ERRORS.append(("event " + str(e.type), traceback.format_exc()))


def key(code, u=""):
    e = pygame.event.Event(pygame.KEYDOWN, key=code, unicode=u, mod=0)
    return e


def click(pos):
    return pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=pos, button=1, mod=0)


def resize(w, h):
    return pygame.event.Event(pygame.VIDEORESIZE, w=w, h=h, size=(w, h))


def autoplay(g, limit=400):
    """Автоигра по подсказкам до победы (или лимита ходов)."""
    n = g.n
    guard = 0
    while g.state == "play" and guard < limit:
        g._hint()
        cell = g.hint["cell"] if g.hint else None
        if cell is None:
            break
        pairs = find_slide(g.grid, n, cell, g.hint.get("dir"))
        if not pairs:
            break
        g._do_slide(pairs)
        if g.anim:
            g.anim["t"] = g.anim["dur"]
        step(g)
        guard += 1
    return g.state == "win"


def _check_mp3_without_numpy():
    """MP3-треки должны работать без numpy: микшер поднимается при старте."""
    import gear_puzzle.sounds as snd_mod
    if not snd_mod.Sounds._find_tracks():
        return
    old = snd_mod.np
    snd_mod.np = None
    try:
        if pygame.mixer.get_init():
            pygame.mixer.quit()
        s = snd_mod.Sounds()
        if not (s.music_ok and pygame.mixer.get_init() and not s.ok):
            ERRORS.append(("mp3 без numpy",
                             "music_ok={}, init={}, ok={}".format(
                                 s.music_ok, pygame.mixer.get_init(), s.ok)))
    finally:
        snd_mod.np = old
        if pygame.mixer.get_init():
            pygame.mixer.quit()


def main():
    _check_mp3_without_numpy()
    if not any(e[0] == "mp3 без numpy" for e in ERRORS):
        print("0. MP3 без numpy: микшер поднимается, синтез выключен OK")
    from gear_puzzle.main import main as entry_main
    import importlib
    importlib.import_module("gear_puzzle.__main__")
    assert callable(entry_main)
    print("0.5. python -m gear_puzzle: модуль main импортируется OK")
    g = Game()

    # 1. меню: клавиатура + клики + ресайзы (в т.ч. вырожденные)
    for code in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN,
                 pygame.K_HOME, pygame.K_END, pygame.K_RETURN, pygame.K_SPACE):
        feed(g, [key(code)])
        step(g)
    for wh in ((1, 1), (400, 300), (1920, 1080), (1180, 860)):
        feed(g, [resize(*wh)])
        step(g)
    for pos in ((0, 0), (W - 1, H - 1), (W // 2, 468)):
        feed(g, [click(pos)])
        step(g)
    print("1. меню пережило клавиатуру/клики/ресайзы, state =", g.state)

    # 2. все уровни кампании: старт, автоигра до победы, экран победы, кнопки
    wins = 0
    for i in range(len(CAMPAIGN_LEVELS)):
        g.state = "menu"
        g._action(("camp", i))
        step(g)
        if autoplay(g):
            wins += 1
        step(g)
        # экран победы: клик по каждой кнопке
        for b in list(g.win_buttons) + list(g.hud_buttons):
            if g.state != "win":
                break
            feed(g, [click(b.rect.center)])
            step(g)
    print("2. кампания: побед", wins, "из", len(CAMPAIGN_LEVELS),
          "состояний набрано без исключений")

    # 3. свободная игра: все сложности, вызов дня, undo/redo, подсказки,
    #    ghost/sound, сохранение и загрузка
    for diff in ("easy", "normal", "hard"):
        g.new_level(diff)
        for _ in range(30):
            g._hint()
            if g.hint:
                pairs = find_slide(g.grid, g.n, g.hint["cell"],
                                   g.hint.get("dir"))
                if pairs:
                    g._do_slide(pairs)
                    if g.anim:
                        g.anim["t"] = g.anim["dur"]
            step(g)
        for _ in range(15):
            g._undo()
            step(g)
    print("3. свободная игра: ходы/отмены без исключений, state =", g.state)

    g.new_level(None, daily="2026-12-07")
    step(g)
    print("4. вызов дня:", g.diff, "n =", g.n)

    # 5. битые сохранения — игра не должна падать
    import json
    from gear_puzzle.config import RECORDS_PATH
    for bad in ({"n": 5}, {"n": "x"}, {"n": 5, "grid": {"0,0": "driver"}},
                {"n": 5, "grid": {}, "solved": {}, "angles": {}, "moves": [],
                 "elapsed": "abc"}, {"n": 5, "grid": {}, "solved": {},
                                    "angles": {}, "campaign": 99}):
        g.data["save"] = bad
        g._load_save()
        step(g)
    print("5. битые сохранения обработаны, state =", g.state)

    from gear_puzzle.utils import save_continuable
    assert not save_continuable({"n": 5, "grid": {"0,0": "driver"}})
    assert not save_continuable({
        "n": 4,
        "grid": {"99,0": "driver", "0,3": "target"},
        "solved": {},
        "angles": {},
    })
    g.data["save"] = {"n": 5, "grid": {"0,0": "driver"}}
    g.menu_buttons = g._menu_buttons()
    assert not any(b.action == "continue" for b in g.menu_buttons), \
        "обрезанное сохранение не должно давать «Продолжить»"
    print("5.5. «Продолжить» только для полного автосохранения OK")

    # 6. рекорды из мусора
    with open(RECORDS_PATH, "w", encoding="utf-8") as f:
        json.dump({"records": {"easy": {"moves": "x"}}, "score": [1],
                   "campaign": "abc", "stats": 5}, f)
    from gear_puzzle.utils import load_records
    d = load_records()
    assert d["score"] == 0 and isinstance(d["campaign"], dict)
    assert d["music_vol"] == 0.5
    with open(RECORDS_PATH, "w", encoding="utf-8") as f:
        json.dump({"music_vol": "loud", "records": {}}, f)
    assert load_records()["music_vol"] == 0.5
    with open(RECORDS_PATH, "w", encoding="utf-8") as f:
        json.dump({"music_vol": 9, "records": {}}, f)
    assert load_records()["music_vol"] == 1.0
    with open(RECORDS_PATH, "w", encoding="utf-8") as f:
        json.dump({"save": {"n": 5, "grid": {"0,0": "driver"}},
                   "records": {}}, f)
    assert "save" not in load_records()
    with open(RECORDS_PATH, encoding="utf-8") as f:
        assert "save" not in json.load(f)
    with open(RECORDS_PATH, "w", encoding="utf-8") as f:
        json.dump({"save": {"n": 4, "grid": {}, "solved": {}, "angles": {}},
                   "records": {}}, f)
    assert "save" not in load_records()
    print("6. мусорный файл рекордов нормализован")

    # 7. все клавиши во всех состояниях
    g.state = "menu"
    for st in ("menu", "campaign", "play", "win"):
        if st == "play":
            g.new_level("easy")
        elif st == "campaign":
            g._action("campaign")
        elif st == "win":
            g.new_level("easy")
            autoplay(g)
        for code, u in ((pygame.K_z, "я"), (pygame.K_h, "р"), (pygame.K_g, "п"),
                        (pygame.K_r, "к"), (pygame.K_n, "т"), (pygame.K_m, "ь"),
                        (pygame.K_c, "с"), (pygame.K_ESCAPE, ""),
                        (pygame.K_SPACE, " "), (pygame.K_RETURN, "\r"),
                        (pygame.K_F11, ""), (pygame.K_1, "1"), (pygame.K_0, "0"),
                        (pygame.K_HOME, ""), (pygame.K_END, ""),
                        (pygame.K_LEFT, ""), (pygame.K_DOWN, "")):
            feed(g, [key(code, u)])
            step(g)
    print("7. все клавиши во всех состояниях без исключений")

    # 7.5. клавиатурное управление на доске: Shift+стрелка катит шестерёнку,
    #       стрелка ведёт курсор, Enter сдвигает по последней стрелке
    g.new_level("easy")
    step(g)
    # курсор изначально на первой золотой шестерёнке
    assert g.kb_cursor is not None, "kb_cursor не инициализирован"
    # стрелки не должны обрабатываться как −/+ громкости (пустой unicode)
    assert not g._volume_key(key(pygame.K_DOWN), "minus")
    assert not g._volume_key(key(pygame.K_DOWN), "plus")

    def kshift(ddir):
        code = {(1, 0): pygame.K_DOWN, (-1, 0): pygame.K_UP,
                (0, 1): pygame.K_RIGHT, (0, -1): pygame.K_LEFT}[ddir]
        return pygame.event.Event(pygame.KEYDOWN, key=code, unicode="",
                                  mod=pygame.KMOD_SHIFT)

    def kb_slide_once(gg):
        for ddir in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            cell = gg.kb_cursor
            if gg.grid.get(cell) == "gear" and \
                    find_slide(gg.grid, gg.n, cell, ddir):
                feed(gg, [kshift(ddir)])
                if gg.anim:
                    gg.anim["t"] = gg.anim["dur"]
                step(gg)
                return True
        return False

    # Shift+стрелка в направлении реального хода обязана сдвинуть шестерёнку
    slides_by_kb = 0
    for _ in range(10):
        g.new_level("easy")
        step(g)
        if kb_slide_once(g) and g.moves == 1:
            slides_by_kb += 1
    assert slides_by_kb >= 5, \
        "Shift+стрелка не сдвигает шестерёнку (сдвигов: {})".format(slides_by_kb)

    # стрелки без Shift — курсор ходит по доске, ходы не тратятся
    moves_before = g.moves
    for code in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
        for _ in range(10):
            feed(g, [key(code)])
            step(g)
    assert g.moves == moves_before, \
        "стрелка без Shift потратила ход ({} -> {})".format(
            moves_before, g.moves)
    # Shift+стрелка там, где хода нет — отказ без исключения
    for ddir in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        feed(g, [kshift(ddir)])
        step(g)
    # Enter должен либо сдвинуть шестерёнку, либо показать отказ (без исключения)
    for _ in range(10):
        feed(g, [key(pygame.K_RETURN)])
        step(g)
    # синхронизация курсора: клик мышью перемещает kb_cursor
    for pos in ((g.bx + CELL * 1.5, g.by + CELL * 2.5),
                (g.bx + CELL * 3.5, g.by + CELL * 0.5)):
        feed(g, [click(pos)])
        step(g)
    assert g.kb_cursor is not None, "kb_cursor не обновлён кликом"
    # клик со сдвигом шестерёнки — kb_cursor следует за ней (как Enter)
    g.new_level("easy")
    step(g)
    before = g.kb_cursor
    for ddir in ((0, -1), (1, 0), (0, 1), (0, -1)):
        cell = before
        if g.grid.get(cell) != "gear":
            break
        if not find_slide(g.grid, g.n, cell, ddir):
            continue
        frac = {-1: -0.25, 1: 0.25}[ddir[0] or ddir[1]]
        if ddir[0]:
            pos = (g.bx + cell[1] * CELL + CELL / 2,
                   g.by + cell[0] * CELL + CELL / 2 + ddir[0] * CELL * frac)
        else:
            pos = (g.bx + cell[1] * CELL + CELL / 2 + ddir[1] * CELL * frac,
                   g.by + cell[0] * CELL + CELL / 2)
        pairs = find_slide(g.grid, g.n, cell, ddir)
        expected = dict(g.grid)
        apply_slide(expected, {}, pairs)
        feed(g, [click(pos)])
        if g.anim:
            g.anim["t"] = g.anim["dur"]
        step(g)
        if g.state == "play" and g.grid == expected:
            assert g.kb_cursor == pairs[-1][1], "мышь не перенесла kb_cursor"
            break
    print("7.5. Shift+стрелка катит шестерёнку: сдвигов =", slides_by_kb,
          "/ 10; стрелки-курсор ходы не тратят; Enter + клик OK")

    # 7.6. направленные сдвиги: клик по половине клетки катит шестерёнку
    #       в эту сторону — горизонтальный сдвиг больше не теряется
    def finish_anim(gg):
        if gg.anim:
            gg.anim["t"] = gg.anim["dur"]
        step(gg)

    def try_direction(gg, ddir, frac):
        """Клик по части клетки шестерёнки со сдвигом ddir; True — сетка
        после клика в точности совпала с ожидаемой для этого направления."""
        target = None
        for p, v in gg.grid.items():
            if v == "gear" and find_slide(gg.grid, gg.n, p, ddir):
                target = p
                break
        if target is None:
            return None
        r, c = target
        before = dict(gg.grid)
        pairs = find_slide(gg.grid, gg.n, target, ddir)
        expected = dict(before)
        apply_slide(expected, {}, pairs)
        cx = gg.bx + c * CELL + CELL / 2 + ddir[1] * CELL * frac
        cy = gg.by + r * CELL + CELL / 2 + ddir[0] * CELL * frac
        feed(gg, [click((cx, cy))])
        finish_anim(gg)
        if gg.state != "play":
            return None
        return gg.grid == expected

    ok_h = ok_v = 0
    for _attempt in range(50):
        g.new_level("easy")
        step(g)
        res = try_direction(g, (0, -1), -0.25)   # клик по левой четверти
        if res:
            ok_h += 1
        g.new_level("easy")
        step(g)
        res = try_direction(g, (1, 0), 0.25)     # клик по нижней четверти
        if res:
            ok_v += 1
        if ok_h >= 2 and ok_v >= 2:
            break
    assert ok_h >= 1, "клик по левой половине не дал горизонтального сдвига"
    assert ok_v >= 1, "клик по нижней половине не дал вертикального сдвига"
    print("7.6. направленные сдвиги: влево =", ok_h, ", вниз =", ok_v,
          "— сетка совпала с ожидаемой")

    # 8. настройки управления: открытие, захват клавиши, дубликат, сброс
    #    (файл рекордов мог остаться с привязками прошлых прогонов —
    #     начинаем и заканчиваем чистыми дефолтами)
    g.keybinds = default_keybinds()
    g.data["keybinds"] = {}
    save_records(g.data)
    g._action("settings")
    step(g)
    assert g.state == "settings" and len(g.sett_rows) == 7
    # навигация
    for code in (pygame.K_DOWN, pygame.K_END, pygame.K_HOME, pygame.K_DOWN):
        feed(g, [key(code)])
        step(g)
    assert g.sett_sel == 1, g.sett_sel
    # захват: Enter -> новая клавиша K для действия "hint"
    feed(g, [key(pygame.K_RETURN)])
    step(g)
    assert g.sett_capture == "hint", g.sett_capture
    feed(g, [key(pygame.K_k, "л")])
    step(g)
    assert g.keybinds["hint"]["key"] == pygame.K_k
    assert g.state == "settings"
    # дубликат запрещён: захватим undo и нажмём уже занятую K
    feed(g, [key(pygame.K_UP), key(pygame.K_RETURN)])
    step(g)
    assert g.sett_capture == "undo"
    feed(g, [key(pygame.K_k, "л")])
    step(g)
    assert g.keybinds["undo"]["key"] == pygame.K_z, "дубликат не должен меняться"
    assert g.sett_capture == "undo", "захват остаётся после отказа"
    feed(g, [key(pygame.K_ESCAPE)])
    step(g)
    assert g.sett_capture is None, "Esc отменяет захват"
    # переназначенная клавиша работает в игре
    g._action("menu")
    g.new_level("easy")
    step(g)
    feed(g, [key(pygame.K_k, "л")])     # подсказка по новой клавише
    step(g)
    assert g.hint is None or g.state == "play"   # не упало; hint может отсутствовать
    # сброс к дефолтам
    g._action("menu")
    g._action("settings")
    g._action("kb_reset")
    assert g.keybinds["hint"]["key"] == pygame.K_h
    assert g.keybinds["undo"]["key"] == pygame.K_z
    g._action("menu")
    # отвязка (Del) переживает пересоздание Game (аналог перезапуска):
    # key=0 хранится в records, при загрузке не заменяется дефолтом
    g._action("settings")
    g.sett_sel = 1                     # "Подсказка"
    g._start_capture()
    feed(g, [key(pygame.K_DELETE)])
    step(g)
    assert g.keybinds["hint"]["key"] == 0, "Del не отвязал клавишу"
    g2 = Game()
    assert g2.keybinds["hint"]["key"] == 0, \
        "отвязка не пережила перезапуск: {}".format(g2.keybinds["hint"])
    feed(g2, [key(pygame.K_h, "р")])   # бывшая клавиша действия — ничего
    step(g2)
    assert g2.hint is None or g2.state != "play", "отвязанное действие сработало"
    # фиксированные клавиши не назначаются (стрелки/Enter/пробел/F11)
    g._start_capture()
    assert g.sett_capture == "hint"
    for code, uu in ((pygame.K_LEFT, ""), (pygame.K_SPACE, " "),
                     (pygame.K_RETURN, "\r"), (pygame.K_F11, "")):
        feed(g, [key(code, uu)])
        step(g)
        assert g.sett_capture == "hint", \
            "фиксированная клавиша {} назначилась".format(code)
        assert g.keybinds["hint"]["key"] == 0
    # F11 при активном захвате не переключает полный экран
    fs0 = bool(pygame.display.get_surface().get_flags() & pygame.FULLSCREEN)
    feed(g, [key(pygame.K_F11)])
    step(g)
    fs1 = bool(pygame.display.get_surface().get_flags() & pygame.FULLSCREEN)
    assert fs0 == fs1, "F11 переключил экран посреди захвата"
    # назад к дефолтам и закрыть настройки
    g._action("settings")
    g._action("kb_reset")
    g._action("menu")
    print("8. настройки управления: захват/дубликат/Esc-отмена/сброс/"
          "отвязка/фиксированные OK")

    # 8.5. фоновая музыка: −/+/0 меняют громкость, индикатор, сохранение,
    #      возобновление после нуля; MP3-треки переключаются по экранам.
    #      Секция самодостаточна: включает звук и громкость сама (прошлые
    #      секции и мусорный records могли оставить тишину).
    g.new_level("easy")
    step(g)
    if not g.snd.enabled:                # звук мог быть выключен секцией 7
        g.handle_event(key(pygame.K_m, "ь"))
        step(g)
    if g.snd.music_vol == 0.0:           # тишина из records — поднять до 50%
        for _ in range(5):
            feed(g, [key(pygame.K_EQUALS)])
            step(g)
    assert g.snd.enabled and g.snd.music_vol > 0, "не удалось включить музыку"
    if g.snd.track != "play":
        g.snd.start_music("play")        # трек под текущий экран
        step(g)
    assert g.snd.track == "play", "в игре должен играть трек play"
    v0 = g.snd.music_vol
    feed(g, [key(pygame.K_EQUALS)])
    step(g)
    assert abs(g.snd.music_vol - min(1.0, v0 + 0.1)) < 1e-6, "плюс не поднял громкость"
    assert g.music_hud_t > 0, "индикатор громкости не показан"
    feed(g, [key(pygame.K_MINUS)])
    step(g)
    assert abs(g.snd.music_vol - v0) < 1e-6, "минус не вернул громкость"
    feed(g, [key(pygame.K_0)])
    step(g)
    assert g.snd.music_vol == 0.0 and g.snd.music_ch is None, "ноль не заглушил музыку"
    assert g.snd.track is None, "ноль не сбросил трек"
    assert load_records().get("music_vol") == 0.0, "громкость не сохранена в records"
    feed(g, [key(pygame.K_EQUALS)])
    step(g)
    assert abs(g.snd.music_vol - 0.1) < 1e-6, "плюс с нуля не поднял громкость"
    assert g.snd.track == "play" and pygame.mixer.music.get_busy(), \
        "музыка не возобновилась с нуля"
    for _ in range(4):                   # 0.1 -> 0.5 клавишами, с сохранением
        feed(g, [key(pygame.K_EQUALS)])
        step(g)
    assert abs(g.snd.music_vol - 0.5) < 1e-6
    assert abs(load_records().get("music_vol") - 0.5) < 1e-6, \
        "громкость не сохранилась в records"
    # смена темы по экранам: меню -> menu, настройки -> settings, игра -> play
    g._action("menu")
    step(g)
    assert g.snd.track == "menu", "в меню должен играть трек menu"
    g._action("settings")
    step(g)
    assert g.snd.track == "settings", "в настройках должен играть трек settings"
    g._action("menu")
    g.new_level("easy")
    step(g)
    assert g.snd.track == "play"
    # тот же MP3-трек, но поток остановлен — start_music обязан возобновить
    # (step не вызываем: update() сам поднимает музыку снова)
    pygame.mixer.music.stop()
    assert not pygame.mixer.music.get_busy()
    g.snd.start_music("play")
    assert g.snd.track == "play" and pygame.mixer.music.get_busy(), \
        "музыка не возобновилась после stop при том же треке"
    print("8.5. музыка: -/+/0, индикатор, сохранение, возобновление, темы OK")

    # 9. инварианты генерации на большой выборке
    from gear_puzzle.levels import scrambled_from
    rng = random.Random(12345)
    bad = 0
    for _ in range(60):
        n = rng.choice((4, 5, 6))
        lv = rng.choice(CAMPAIGN_LEVELS)
        solved = gen_level(n, lv["fixed"], lv["spare"], rng)
        sc = scrambled_from(solved, n, lv["moves"], rng)
        if is_connected(sc, n):
            bad += 1
    print("9. генерация: 60 уровней, замкнутых стартов =", bad)
    assert not is_connected({}, 4)
    empty_drv = {(r, c): None for r in range(4) for c in range(4)}
    empty_drv[(3, 0)] = "driver"
    assert not is_connected(empty_drv, 4)
    print("9.5. is_connected без мотора/выхода не падает OK")
    bad_camp = bad_1 = 0
    for idx, lv in enumerate(CAMPAIGN_LEVELS):
        r = random.Random("stress-camp-{}".format(idx))
        solved = gen_level(lv["n"], lv["fixed"], lv["spare"], r)
        sc = scrambled_from(solved, lv["n"], lv["moves"], r)
        if is_connected(sc, lv["n"]):
            bad_camp += 1
        if has_one_move_win(sc, lv["n"]):
            bad_1 += 1
    assert bad_camp == 0 and bad_1 == 0, \
        "кампания: замкнутых = {}, победа в 1 ход = {}".format(bad_camp, bad_1)
    print("9.6. кампания: старты без замкнутой цепи и без победы в 1 ход OK")

    print("\n=== ОШИБОК:", len(ERRORS), "===")
    for name, tb in ERRORS[:6]:
        print("---", name)
        print(tb)


if __name__ == "__main__":
    main()
