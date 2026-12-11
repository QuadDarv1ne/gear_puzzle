# -*- coding: utf-8 -*-
"""Генерация и логика уровней: цепи шестерёнок, перемешивание, сдвиги."""

from collections import deque

from .config import PASSABLE
from .utils import neighbors4


def bfs_chain(grid, n, start):
    """Цепь сцепленных шестерёнок от start: {клетка: глубина}."""
    depth = {start: 0}
    dq = deque([start])
    while dq:
        p = dq.popleft()
        for q in neighbors4(p):
            if 0 <= q[0] < n and 0 <= q[1] < n and q not in depth \
                    and grid.get(q) in PASSABLE:
                depth[q] = depth[p] + 1
                dq.append(q)
    return depth


def is_connected(grid, n):
    """Замкнута ли цепь от мотора до выхода."""
    start = tgt = None
    for p, v in grid.items():
        if v == "driver":
            start = p
        elif v == "target":
            tgt = p
    if start is None or tgt is None:
        return False
    return tgt in bfs_chain(grid, n, start)


def gen_level(n, k_fixed, k_spare, rng):
    """Сгенерировать РЕШЁННЫЙ уровень (до перемешивания).

    Доска в основном состоит из пустых гнёзд; вдоль случайного монотонного
    пути от мотора до выхода расставлены шестерёнки (часть закреплена),
    плюс несколько запасных шестерёнок вне пути.

    Гарантии:
      * в решённом состоянии мотор соединён с выходом;
      * одни лишь закреплённые шестерёнки цепь не замыкают.
    """
    driver, target = (n - 1, 0), (0, n - 1)
    all_cells = [(r, c) for r in range(n) for c in range(n)]
    for _ in range(500):
        # случайный монотонный путь от мотора к выходу
        path = [driver]
        r, c = driver
        while (r, c) != target:
            steps = []
            if r > 0:
                steps.append((-1, 0))
            if c < n - 1:
                steps.append((0, 1))
            dr, dc = rng.choice(steps)
            r += dr
            c += dc
            path.append((r, c))
        path_set = set(path)
        inter = path[1:-1]
        off_path = [p for p in all_cells
                    if p not in path_set and p != driver and p != target]
        if len(inter) < k_fixed + 1 or len(off_path) < k_spare:
            continue
        fixed_cells = set(rng.sample(inter, k_fixed))
        spare_cells = set(rng.sample(off_path, k_spare))
        grid = {p: None for p in all_cells}
        grid[driver] = "driver"
        grid[target] = "target"
        for p in inter:
            grid[p] = "fixed" if p in fixed_cells else "gear"
        for p in spare_cells:
            grid[p] = "gear"
        g2 = {p: (v if v in ("fixed", "driver", "target") else None)
              for p, v in grid.items()}
        if is_connected(g2, n):
            continue
        return grid
    raise RuntimeError("не удалось сгенерировать уровень")


def scramble_grid(grid, n, moves, rng):
    """Случайное блуждание легальными сдвигами (итог всегда разрешим)."""
    g = dict(grid)
    for _ in range(moves):
        opts = []
        for p, v in g.items():
            if v == "gear":
                for q in neighbors4(p):
                    if 0 <= q[0] < n and 0 <= q[1] < n and g.get(q) is None:
                        opts.append((p, q))
        if not opts:
            break
        src, dst = rng.choice(opts)
        g[dst], g[src] = "gear", None
    return g


def has_one_move_win(grid, n):
    """Верна ли победа одним ходом (такой старт выглядит сломанным)."""
    for p, v in list(grid.items()):
        if v == "gear":
            pairs = find_slide(grid, n, p)
            if pairs:
                g2 = dict(grid)
                apply_slide(g2, {}, pairs)
                if is_connected(g2, n):
                    return True
    return False


def scrambled_from(solved, n, moves, rng):
    """Перемешать решённый уровень: цепь разомкнута,
    победа не достигается одним ходом, разрешимость гарантирована
    (обратимостью случайного блуждания)."""
    for _ in range(200):
        g = scramble_grid(solved, n, moves, rng)
        if is_connected(g, n):
            continue
        if has_one_move_win(g, n):
            continue
        return g
    # запасной вариант: сильнее мешаем, проверяем разомкнутость и не «1 ход»
    for _ in range(200):
        g = scramble_grid(solved, n, moves * 3, rng)
        if is_connected(g, n):
            continue
        if has_one_move_win(g, n):
            continue
        return g
    # последняя страховка: снова от решённой, с нарастающей силой перемешивания
    for mult in (5, 8, 12, 20):
        for _ in range(150):
            g = scramble_grid(solved, n, moves * mult, rng)
            if is_connected(g, n) or has_one_move_win(g, n):
                continue
            return g
    raise RuntimeError("не удалось перемешать уровень без замкнутой цепи")


def find_slide(grid, n, pos, direction=None):
    """Куда сдвинется шестерёнка: список пар (откуда, куда) или None.

    Поддерживает сдвиг целого ряда (как в классических пятнашках).
    direction — кортеж (dr, dc): рассматривать только это направление
    (подсказка знает точный сдвиг); None — кратчайший из четырёх.
    """
    if grid.get(pos) != "gear":
        return None
    dirs = (direction,) if direction is not None \
        else ((1, 0), (-1, 0), (0, 1), (0, -1))
    best = None
    r0, c0 = pos
    for dr, dc in dirs:
        r, c = r0 + dr, c0 + dc
        path = []
        while 0 <= r < n and 0 <= c < n:
            v = grid.get((r, c))
            if v is None:
                pairs = []
                prev = (r, c)
                for p in reversed([pos] + path):
                    pairs.append((p, prev))
                    prev = p
                if best is None or len(pairs) < len(best):
                    best = pairs
                break
            if v != "gear":
                break
            path.append((r, c))
            r += dr
            c += dc
    return best


def apply_slide(grid, angles, pairs):
    for src, dst in pairs:
        grid[dst] = grid[src]
        grid[src] = None
        angles[dst] = angles.get(src, 0.0)
        angles[src] = 0.0


# ------------------------------------------------------------ решатель-подсказка
def _component(gears, static, n, start):
    """Клетки, сцепленные с start (шестерёнки + неподвижные элементы)."""
    passable = gears | static
    seen = {start}
    dq = deque([start])
    while dq:
        p = dq.popleft()
        for q in neighbors4(p):
            if 0 <= q[0] < n and 0 <= q[1] < n and q not in seen and q in passable:
                seen.add(q)
                dq.append(q)
    return seen


def _slides(gears, static, n):
    """Все сдвиги из состояния: (клетка-источник, направление, новый набор)."""
    for p in gears:
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            r, c = p[0] + dr, p[1] + dc
            path = []
            while 0 <= r < n and 0 <= c < n:
                q = (r, c)
                if q in static:
                    break
                if q not in gears:
                    # сдвигаем цепочку p -> ... -> q (весь ряд до пустой клетки)
                    out = set(gears)
                    prev = q
                    for cell in reversed([p] + path):
                        out.discard(cell)
                        out.add(prev)
                        prev = cell
                    yield p, (dr, dc), frozenset(out)
                    break
                path.append(q)
                r += dr
                c += dc


def solve_hint(grid, solved_grid, n, width=25, depth=30):
    """Первый ход, ведущий к замыканию цепи (beam search).

    Жадный выбор хода застревает в циклах на большинстве уровней — здесь
    просматривается несколько вариантов вперёд. Возвращает (клетка,
    направление (dr, dc)) или None. Направление важно: find_slide без него
    может выбрать другой сдвиг той же клетки, и подсказка не сойдётся к цели.
    """
    gears = frozenset(p for p, v in grid.items() if v == "gear")
    static = frozenset(p for p, v in grid.items()
                       if v in ("fixed", "driver", "target"))
    goal = frozenset(p for p, v in solved_grid.items() if v == "gear")
    driver, target = (n - 1, 0), (0, n - 1)

    def score(state):
        comp = _component(state, static, n, driver)
        if target in comp:
            return 1e9
        in_place = len(state & goal)
        dist = min(abs(target[0] - q[0]) + abs(target[1] - q[1]) for q in comp)
        return in_place * 4.0 - dist * 3.0 + len(comp) * 0.5

    beam = [(score(gears), gears, None)]      # (оценка, состояние, первый ход)
    seen = {gears}
    for _ in range(depth):
        cand = []
        for _s, cur, first in beam:
            for src, direction, new in _slides(cur, static, n):
                if new in seen:
                    continue
                seen.add(new)
                first_move = (src, direction) if first is None else first
                if target in _component(new, static, n, driver):
                    return first_move
                cand.append((score(new), new, first_move))
        if not cand:
            return None
        cand.sort(key=lambda t: -t[0])
        beam = [(s, st, f) for s, st, f in cand[:width]]
    return None

