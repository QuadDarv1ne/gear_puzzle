# -*- coding: utf-8 -*-
"""Запуск пакета: python -m gear_puzzle."""

from .main import main

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
