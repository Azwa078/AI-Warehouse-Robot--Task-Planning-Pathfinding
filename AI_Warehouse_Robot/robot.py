"""
robot.py
Represents the animated warehouse robot, its grid/pixel position,
inventory (pending & collected products), active route, and movement animation.
"""

from typing import List, Optional, Tuple

from battery import BatteryManager
from config import CELL_SIZE, GRID_ORIGIN_X, GRID_ORIGIN_Y, ROBOT_SPEED_PX

Coord = Tuple[int, int]


def grid_to_pixel_center(pos: Coord) -> List[float]:
    r, c = pos
    x = GRID_ORIGIN_X + c * CELL_SIZE + CELL_SIZE / 2.0
    y = GRID_ORIGIN_Y + r * CELL_SIZE + CELL_SIZE / 2.0
    return [float(x), float(y)]


class Robot:
    def __init__(self, start_pos: Coord) -> None:
        self.start_pos: Coord = start_pos
        self.grid_pos: Coord = start_pos
        self.pixel_pos: List[float] = grid_to_pixel_center(start_pos)
        self.facing_angle: float = 0.0

        self.battery: BatteryManager = BatteryManager()

        self.current_path: List[Coord] = []
        self.path_index: int = 0
        self.explored_cells: List[Coord] = []
        self.moving_to_next_cell: bool = False
        self.next_target_cell: Optional[Coord] = None

        self.pending_products: List[str] = []
        self.collected_products: List[str] = []
        self.delivered_products: List[str] = []

        self.current_task: str = "Idle — Add products and start an order"
        self.destination: Optional[Coord] = None
        self.state: str = "IDLE"

    def reset(self, start_pos: Coord) -> None:
        self.start_pos = start_pos
        self.grid_pos = start_pos
        self.pixel_pos = grid_to_pixel_center(start_pos)
        self.facing_angle = 0.0

        self.battery.reset()
        self.current_path.clear()
        self.path_index = 0
        self.explored_cells.clear()
        self.moving_to_next_cell = False
        self.next_target_cell = None

        self.pending_products.clear()
        self.collected_products.clear()
        self.delivered_products.clear()

        self.current_task = "Idle — Add products and start an order"
        self.destination = None
        self.state = "IDLE"

    def assign_route(
        self, path: List[Coord], explored: List[Coord], destination: Coord
    ) -> None:
        self.current_path = list(path)
        self.path_index = 0
        self.explored_cells = list(explored)
        self.destination = destination
        self.moving_to_next_cell = False
        self.next_target_cell = None
        self.pixel_pos = grid_to_pixel_center(self.grid_pos)

    def clear_route(self) -> None:
        self.current_path.clear()
        self.path_index = 0
        self.moving_to_next_cell = False
        self.next_target_cell = None
        self.destination = None

    def begin_next_cell_step(self) -> Optional[Coord]:
        if self.path_index + 1 >= len(self.current_path):
            return None
        nxt = self.current_path[self.path_index + 1]
        self.next_target_cell = nxt
        self.moving_to_next_cell = True

        dr = nxt[0] - self.grid_pos[0]
        dc = nxt[1] - self.grid_pos[1]
        if dc == 1:
            self.facing_angle = 0.0
        elif dc == -1:
            self.facing_angle = 180.0
        elif dr == -1:
            self.facing_angle = 90.0
        elif dr == 1:
            self.facing_angle = 270.0
        return nxt

    def update_animation(self, dt_seconds: float) -> Optional[Coord]:
        if not self.moving_to_next_cell or self.next_target_cell is None:
            return None

        target_px = grid_to_pixel_center(self.next_target_cell)
        dx = target_px[0] - self.pixel_pos[0]
        dy = target_px[1] - self.pixel_pos[1]
        dist = (dx * dx + dy * dy) ** 0.5
        step_dist = ROBOT_SPEED_PX * dt_seconds

        if dist <= step_dist or dist == 0.0:
            self.pixel_pos = [target_px[0], target_px[1]]
            self.grid_pos = self.next_target_cell
            self.path_index += 1
            self.moving_to_next_cell = False
            arrived = self.next_target_cell
            self.next_target_cell = None
            return arrived

        self.pixel_pos[0] += (dx / dist) * step_dist
        self.pixel_pos[1] += (dy / dist) * step_dist
        return None

    def collect_product(self, product: str) -> None:
        if product in self.pending_products:
            self.pending_products.remove(product)
        if product not in self.collected_products:
            self.collected_products.append(product)

    def deliver_all_collected(self) -> None:
        for item in self.collected_products:
            if item not in self.delivered_products:
                self.delivered_products.append(item)
        self.collected_products.clear()
