#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Точка входа рядом с main.py: python main.py"""

from gear_puzzle.main import main

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass