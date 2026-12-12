"""
warehouse.py
Defines the 2D Warehouse grid environment, cell traversability, movement costs,
product shelf mappings, charging stations, endpoint validation, and dynamic obstacles.
"""

from typing import Dict, List, Optional, Set, Tuple
import copy

from config import (
    CELL_CHARGER,
    CELL_DYNAMIC_OBSTACLE,
    CELL_HIGH_TRAFFIC,
    CELL_OPEN,
    CELL_PACKING,
    CELL_ROBOT_START,
    CELL_SHELF,
    CELL_WALL,
    COST_HIGH_TRAFFIC,
    COST_NORMAL,
    DEFAULT_WAREHOUSE_GRID,
    PRODUCT_SHELVES,
)

Coord = Tuple[int, int]


class Warehouse:
    """Represents the 2D warehouse grid and provides map query helpers."""

    def __init__(
        self,
        grid_layout: Optional[List[List[str]]] = None,
        product_shelves: Optional[Dict[str, List[Coord]]] = None,
    ) -> None:
        self.base_grid: List[List[str]] = copy.deepcopy(
            grid_layout if grid_layout is not None else DEFAULT_WAREHOUSE_GRID
        )
        self.rows: int = len(self.base_grid)
        self.cols: int = len(self.base_grid[0]) if self.rows > 0 else 0

        self.grid: List[List[str]] = copy.deepcopy(self.base_grid)
        self.product_shelves: Dict[str, List[Coord]] = copy.deepcopy(
            product_shelves if product_shelves is not None else PRODUCT_SHELVES
        )

        self.start_pos: Coord = (1, 1)
        self.packing_station: Coord = (10, 7)
        self.charging_stations: List[Coord] = []
        self.shelf_to_product: Dict[Coord, str] = {}
        self.dynamic_obstacles: Set[Coord] = set()

        self._scan_special_cells()

    def _scan_special_cells(self) -> None:
        """Identify special warehouse locations from the base grid."""
        self.charging_stations.clear()
        self.shelf_to_product.clear()

        for r in range(self.rows):
            for c in range(self.cols):
                cell = self.base_grid[r][c]
                if cell == CELL_ROBOT_START:
                    self.start_pos = (r, c)
                elif cell == CELL_PACKING:
                    self.packing_station = (r, c)
                elif cell == CELL_CHARGER:
                    self.charging_stations.append((r, c))

        for product, coords in self.product_shelves.items():
            for coord in coords:
                if self.in_bounds(coord):
                    self.shelf_to_product[coord] = product

    def reset(self) -> None:
        """Restore the warehouse grid to its initial layout and clear dynamic obstacles."""
        self.grid = copy.deepcopy(self.base_grid)
        self.dynamic_obstacles.clear()

    def in_bounds(self, pos: Coord) -> bool:
        """Return True if (row, col) lies inside the grid boundaries."""
        r, c = pos
        return 0 <= r < self.rows and 0 <= c < self.cols

    def get_cell_type(self, pos: Coord) -> str:
        """Return the active cell symbol at pos."""
        if not self.in_bounds(pos):
            return CELL_WALL
        if pos in self.dynamic_obstacles:
            return CELL_DYNAMIC_OBSTACLE
        return self.grid[pos[0]][pos[1]]

    def is_blocked(self, pos: Coord) -> bool:
        """Return True if pos is out of bounds, a wall/static shelf, or a dynamic obstacle."""
        if not self.in_bounds(pos):
            return True
        if pos in self.dynamic_obstacles:
            return True
        return self.grid[pos[0]][pos[1]] == CELL_WALL

    def is_traversable(self, pos: Coord) -> bool:
        """Return True if the robot can legally enter pos."""
        return not self.is_blocked(pos)

    def is_valid_endpoint(self, pos: Coord) -> Tuple[bool, str]:
        """
        Validate whether pos can be selected as a starting or ending point.
        Rejects invalid coordinates, walls, shelves, and dynamic obstacles.
        """
        if not isinstance(pos, tuple) or len(pos) != 2 or not self.in_bounds(pos):
            return False, f"Invalid coordinate {pos}: outside warehouse grid."
        if pos in self.dynamic_obstacles:
            return False, f"Cannot select {pos}: blocked by a dynamic obstacle."
        if self.is_blocked(pos):
            return False, f"Cannot select {pos}: cell is a wall or blocked shelf."
        if self.base_grid[pos[0]][pos[1]] == CELL_SHELF:
            return False, f"Cannot select {pos}: cell is a product shelf."
        return True, f"Valid position {pos}."

    def get_move_cost(self, pos: Coord) -> int:
        """Return the movement cost for entering pos."""
        if self.get_cell_type(pos) == CELL_HIGH_TRAFFIC:
            return COST_HIGH_TRAFFIC
        return COST_NORMAL

    def get_neighbors(self, pos: Coord) -> List[Coord]:
        """Return valid 4-directional traversable neighbors of pos."""
        r, c = pos
        candidates = [(r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)]
        return [nxt for nxt in candidates if self.is_traversable(nxt)]

    def get_product_at(self, pos: Coord) -> Optional[str]:
        """Return the product name stored at shelf coordinate pos, if any."""
        return self.shelf_to_product.get(pos)

    def get_shelves_for_product(self, product: str) -> List[Coord]:
        """Return all shelf coordinates stocking the given product."""
        return list(self.product_shelves.get(product, []))

    def get_nearest_charger(self, pos: Coord) -> Coord:
        """Return the charging station closest to pos by Manhattan distance."""
        if not self.charging_stations:
            return self.start_pos
        return min(
            self.charging_stations,
            key=lambda ch: abs(ch[0] - pos[0]) + abs(ch[1] - pos[1]),
        )

    def add_dynamic_obstacle(
        self, pos: Coord, robot_pos: Optional[Coord] = None
    ) -> Tuple[bool, str]:
        """
        Place a temporary dynamic obstacle on an open or high-traffic cell.
        Protects walls, special stations, and the robot's current cell.
        """
        if not self.in_bounds(pos):
            return False, "Position is outside the warehouse grid."
        if robot_pos is not None and pos == robot_pos:
            return False, "Cannot place obstacle on the robot's current position."
        if pos in self.dynamic_obstacles:
            return False, f"Dynamic obstacle already exists at {pos}."

        base_cell = self.base_grid[pos[0]][pos[1]]
        if base_cell == CELL_WALL:
            return False, f"Cell {pos} is already a permanent wall/shelf."
        if base_cell in (CELL_ROBOT_START, CELL_SHELF, CELL_CHARGER, CELL_PACKING):
            return False, f"Cannot block special station {base_cell} at {pos}."

        if base_cell in (CELL_OPEN, CELL_HIGH_TRAFFIC):
            self.dynamic_obstacles.add(pos)
            return True, f"Dynamic obstacle placed at {pos}."
        return False, f"Cannot place obstacle on cell {pos}."

    def remove_dynamic_obstacle(self, pos: Coord) -> Tuple[bool, str]:
        """Remove a dynamic obstacle at pos if one exists."""
        if pos in self.dynamic_obstacles:
            self.dynamic_obstacles.remove(pos)
            return True, f"Dynamic obstacle removed from {pos}."
        return False, f"No dynamic obstacle at {pos}."

    def toggle_dynamic_obstacle(
        self, pos: Coord, robot_pos: Optional[Coord] = None
    ) -> Tuple[bool, str]:
        """Toggle a dynamic obstacle on or off at pos."""
        if pos in self.dynamic_obstacles:
            return self.remove_dynamic_obstacle(pos)
        return self.add_dynamic_obstacle(pos, robot_pos)
