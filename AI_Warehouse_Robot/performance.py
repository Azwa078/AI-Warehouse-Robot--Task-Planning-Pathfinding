"""
performance.py
Tracks live simulation metrics and runs controlled side-by-side comparisons
across BFS, UCS, A*, and Greedy Best-First Search.
"""

from dataclasses import dataclass
from typing import List, Tuple

from algorithms import SearchResult
from algorithms.astar import astar_search
from algorithms.bfs import bfs_search
from algorithms.greedy import greedy_search
from algorithms.ucs import ucs_search

Coord = Tuple[int, int]

ALGORITHM_EXPLANATIONS = [
    (
        "BFS vs UCS",
        "BFS explores level-by-level and minimizes step count assuming equal edge weights. "
        "UCS uses a priority queue ordered by cumulative cost g(n), so it avoids cost-5 "
        "high-traffic aisles whenever a cheaper open-floor detour exists.",
    ),
    (
        "UCS vs A*",
        "Both UCS and A* guarantee optimal lowest-cost paths when the heuristic is admissible. "
        "UCS expands uniformly in all directions using g(n), whereas A* adds Manhattan distance "
        "h(n) to guide search toward the goal and typically explores far fewer nodes.",
    ),
    (
        "A* vs Greedy Best-First",
        "A* minimizes f(n) = g(n) + h(n), balancing cost-so-far with estimated remaining cost "
        "to guarantee optimality. Greedy Best-First uses only h(n), rushing toward the goal "
        "and often cutting through high-traffic zones or taking costlier detours.",
    ),
    (
        "Path Length vs Movement Cost",
        "Path length counts discrete grid steps (edges). Movement cost sums actual cell traversal "
        "weights (1 for open floor, 5 for high-traffic). A shorter path through high-traffic "
        "cells can have a much higher movement cost than a longer open-floor route.",
    ),
]


@dataclass
class PerformanceTracker:
    active_algorithm: str = "A*"
    last_search_time_ms: float = 0.0
    total_search_time_ms: float = 0.0
    last_nodes_explored: int = 0
    total_nodes_explored: int = 0
    planned_path_length: int = 0
    steps_taken: int = 0
    total_movement_cost: float = 0.0

    def reset(self, algorithm_name: str = "A*") -> None:
        self.active_algorithm = algorithm_name
        self.last_search_time_ms = 0.0
        self.total_search_time_ms = 0.0
        self.last_nodes_explored = 0
        self.total_nodes_explored = 0
        self.planned_path_length = 0
        self.steps_taken = 0
        self.total_movement_cost = 0.0

    def record_search(self, result: SearchResult) -> None:
        self.active_algorithm = result.algorithm
        self.last_search_time_ms = result.execution_time_ms
        self.total_search_time_ms += result.execution_time_ms
        self.last_nodes_explored = result.nodes_explored
        self.total_nodes_explored += result.nodes_explored
        self.planned_path_length = result.path_length

    def record_step(self, move_cost: int) -> None:
        self.steps_taken += 1
        self.total_movement_cost += float(move_cost)


class ComparisonRunner:
    def run_comparison(self, warehouse, start: Coord, goal: Coord) -> List[SearchResult]:
        runners = [bfs_search, ucs_search, astar_search, greedy_search]
        return [fn(warehouse, start, goal) for fn in runners]

    @staticmethod
    def get_explanations() -> List[Tuple[str, str]]:
        return list(ALGORITHM_EXPLANATIONS)
