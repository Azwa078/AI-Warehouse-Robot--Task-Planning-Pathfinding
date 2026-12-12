"""
obstacle_manager.py
Handles dynamic obstacles, collision lookahead, and route recalculation counts.
"""

from typing import List, Optional, Tuple

Coord = Tuple[int, int]


class ObstacleManager:
    def __init__(self, warehouse) -> None:
        self.warehouse = warehouse
        self.total_added: int = 0
        self.recalculations: int = 0

    def reset(self) -> None:
        self.warehouse.dynamic_obstacles.clear()
        self.total_added = 0
        self.recalculations = 0

    @property
    def active_count(self) -> int:
        return len(self.warehouse.dynamic_obstacles)

    def place_or_toggle_at(
        self, pos: Coord, robot_pos: Optional[Coord] = None
    ) -> Tuple[bool, str]:
        was_present = pos in self.warehouse.dynamic_obstacles
        ok, msg = self.warehouse.toggle_dynamic_obstacle(pos, robot_pos=robot_pos)
        if ok and not was_present:
            self.total_added += 1
        return ok, msg

    def place_obstacle_ahead(
        self, robot_pos: Coord, active_path: List[Coord], path_index: int
    ) -> Tuple[bool, Optional[Coord], str]:
        if active_path and path_index + 1 < len(active_path):
            for candidate in active_path[path_index + 1 :]:
                ok, msg = self.warehouse.add_dynamic_obstacle(candidate, robot_pos=robot_pos)
                if ok:
                    self.total_added += 1
                    return True, candidate, msg

        for neighbor in self.warehouse.get_neighbors(robot_pos):
            ok, msg = self.warehouse.add_dynamic_obstacle(neighbor, robot_pos=robot_pos)
            if ok:
                self.total_added += 1
                return True, neighbor, msg

        return False, None, "No eligible open cell available to place a dynamic obstacle."

    def is_next_step_blocked(self, path: List[Coord], path_index: int) -> bool:
        if not path or path_index + 1 >= len(path):
            return False
        next_cell = path[path_index + 1]
        return self.warehouse.is_blocked(next_cell)

    def is_remaining_path_blocked(self, path: List[Coord], path_index: int) -> bool:
        if not path or path_index + 1 >= len(path):
            return False
        return any(self.warehouse.is_blocked(cell) for cell in path[path_index + 1 :])

    def record_recalculation(self) -> None:
        self.recalculations += 1
