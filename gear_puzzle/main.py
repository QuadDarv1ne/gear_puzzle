#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Точка входа: игровой цикл (python -m gear_puzzle)."""

import pygame

from .config import FPS
from .game import Game


def main():
    game = Game()
    running = True
    while running:
        dt = min(game.clock.tick(FPS) / 1000.0, 0.05)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                game.handle_event(event)
        game.update(dt)
        game.draw()
        game.present()
    game._save_state()
    pygame.quit()