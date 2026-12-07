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
    start = next(p for p, v in grid.items() if v == "driver")
    tgt = next(p for p, v in grid.items() if v == "target")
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
    # запасной вариант: сильнее мешаем, проверяем хотя бы разомкнутость
    for _ in range(200):
        g = scramble_grid(solved, n, moves * 3, rng)
        if not is_connected(g, n):
            return g
    # последняя страховка: старт с уже собранной цепью выглядит сломанным
    # (лампа красная, а механизм готов) — мешаем, пока цепь не разомкнётся
    for _ in range(100):
        if not is_connected(g, n):
            break
        g = scramble_grid(g, n, moves * 3, rng)
    return g


def find_slide(grid, n, pos):
    """Куда сдвинется шестерёнка: список пар (откуда, куда) или None.

    Поддерживает сдвиг целого ряда (как в классических пятнашках).
    """
    if grid.get(pos) != "gear":
        return None
    best = None
    r0, c0 = pos
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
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
