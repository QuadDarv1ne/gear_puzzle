#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Точка входа игры "Шестерёнки": игровой цикл."""

import pygame

from gear_puzzle.config import FPS
from gear_puzzle.game import Game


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


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
