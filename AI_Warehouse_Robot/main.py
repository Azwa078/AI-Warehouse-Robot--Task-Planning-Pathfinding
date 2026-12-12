"""
main.py
Entry point for the AI Warehouse Robot: Task Planning & Pathfinding application.
"""

import sys
import pygame

from config import FPS, WINDOW_HEIGHT, WINDOW_TITLE, WINDOW_WIDTH
from simulation import SimulationEngine
from ui import WarehouseUI


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption(WINDOW_TITLE)
    clock = pygame.time.Clock()

    engine = SimulationEngine()
    ui = WarehouseUI(screen, engine)

    running = True
    while running:
        dt_seconds = clock.tick(FPS) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                ui.handle_event(event)

        engine.update(dt_seconds)
        ui.render()

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
