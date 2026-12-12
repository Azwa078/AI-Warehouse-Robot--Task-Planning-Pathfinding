"""
algorithms/bfs.py
Breadth-First Search (BFS) implementation for unweighted shortest-step pathfinding.
"""

from collections import deque
import time
from typing import Dict, Set

from algorithms import Coord, SearchResult, reconstruct_path


def bfs_search(warehouse, start: Coord, goal: Coord) -> SearchResult:
    t0 = time.perf_counter()

    if not warehouse.is_traversable(start) or not warehouse.is_traversable(goal):
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResult(algorithm="BFS", found=False, execution_time_ms=elapsed)

    if start == goal:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResult(
            algorithm="BFS",
            found=True,
            path=[start],
            explored=[start],
            path_length=0,
            total_cost=0.0,
            nodes_explored=1,
            execution_time_ms=elapsed,
        )

    queue: deque = deque([start])
    visited: Set[Coord] = {start}
    parent: Dict[Coord, Coord] = {start: None}
    explored: list = []

    while queue:
        current = queue.popleft()
        explored.append(current)

        if current == goal:
            path = reconstruct_path(parent, start, goal)
            total_cost = sum(warehouse.get_move_cost(cell) for cell in path[1:])
            elapsed = (time.perf_counter() - t0) * 1000.0
            return SearchResult(
                algorithm="BFS",
                found=True,
                path=path,
                explored=explored,
                path_length=len(path) - 1,
                total_cost=float(total_cost),
                nodes_explored=len(explored),
                execution_time_ms=elapsed,
            )

        for neighbor in warehouse.get_neighbors(current):
            if neighbor not in visited:
                visited.add(neighbor)
                parent[neighbor] = current
                queue.append(neighbor)

    elapsed = (time.perf_counter() - t0) * 1000.0
    return SearchResult(
        algorithm="BFS",
        found=False,
        explored=explored,
        nodes_explored=len(explored),
        execution_time_ms=elapsed,
    )
