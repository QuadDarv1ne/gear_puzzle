#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gear_puzzle.utils import (_norm_keybinds, _valid_daily, save_continuable)


class UtilsTests(unittest.TestCase):
    def test_valid_daily_requires_real_iso_date(self):
        self.assertEqual(_valid_daily("2024-02-29"), "2024-02-29")
        self.assertIsNone(_valid_daily("2023-02-29"))
        self.assertIsNone(_valid_daily("2024-2-29"))
        self.assertIsNone(_valid_daily("garbage"))

    def test_keybind_duplicates_are_removed(self):
        bindings = {
            "undo": {"key": 122, "uni": "я"},
            "hint": {"key": 122, "uni": "я"},
            "ghost": {"key": 0, "uni": ""},
        }
        normalized = _norm_keybinds(bindings)
        self.assertIn("undo", normalized)
        self.assertNotIn("hint", normalized)
        self.assertEqual(normalized["ghost"], {"key": 0, "uni": ""})

    def test_save_continuable_rejects_invalid_grid_and_angles(self):
        n = 4
        grid = {(r, c): None for r in range(n) for c in range(n)}
        grid[(n - 1, 0)] = "driver"
        grid[(0, n - 1)] = "target"
        solved = dict(grid)
        angles = {key: 0.0 for key in grid}
        valid = {
            "n": n,
            "grid": {"{},{}".format(r, c): v for (r, c), v in grid.items()},
            "solved": {"{},{}".format(r, c): v for (r, c), v in solved.items()},
            "angles": {"{},{}".format(r, c): v for (r, c), v in angles.items()},
        }
        self.assertTrue(save_continuable(valid))

        duplicate = dict(valid)
        duplicate["grid"] = dict(valid["grid"])
        duplicate["grid"]["0,0"] = "driver"
        self.assertFalse(save_continuable(duplicate))

        nonfinite = dict(valid)
        nonfinite["angles"] = dict(valid["angles"])
        nonfinite["angles"]["0,0"] = float("inf")
        self.assertFalse(save_continuable(nonfinite))

        invalid_daily = dict(valid)
        invalid_daily["daily"] = "2024-2-29"
        self.assertFalse(save_continuable(invalid_daily))


if __name__ == "__main__":
    unittest.main()
