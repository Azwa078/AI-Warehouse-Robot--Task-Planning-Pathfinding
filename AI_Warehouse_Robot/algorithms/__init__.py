"""
algorithms/__init__.py
Shared search result container and admissible Manhattan heuristic
for all warehouse pathfinding algorithms.
"""

from dataclasses import dataclass, field
from typing import List, Tuple

from config import MIN_MOVE_COST

Coord = Tuple[int, int]


@dataclass
class SearchResult:
    """Standardized output returned by every pathfinding algorithm."""

    algorithm: str
    found: bool
    path: List[Coord] = field(default_factory=list)
    explored: List[Coord] = field(default_factory=list)
    path_length: int = 0
    total_cost: float = 0.0
    nodes_explored: int = 0
    execution_time_ms: float = 0.0


def manhattan_distance(a: Coord, b: Coord) -> int:
    """
    Admissible Manhattan distance heuristic:
        h(n) = (|x1 - x2| + |y1 - y2|) * MIN_MOVE_COST
    """
    return (abs(a[0] - b[0]) + abs(a[1] - b[1])) * MIN_MOVE_COST


def reconstruct_path(parent: dict, start: Coord, goal: Coord) -> List[Coord]:
    """Reconstruct path from start to goal using parent pointers."""
    path: List[Coord] = []
    current = goal
    while current is not None:
        path.append(current)
        if current == start:
            break
        current = parent.get(current)
    path.reverse()
    return path
