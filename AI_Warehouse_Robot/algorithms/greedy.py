"""
algorithms/greedy.py
Greedy Best-First Search implementation using only heuristic f(n) = h(n).
"""

import heapq
import time
from typing import Dict, List, Set, Tuple

from algorithms import Coord, SearchResult, manhattan_distance, reconstruct_path


def greedy_search(warehouse, start: Coord, goal: Coord) -> SearchResult:
    t0 = time.perf_counter()

    if not warehouse.is_traversable(start) or not warehouse.is_traversable(goal):
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResult(algorithm="Greedy", found=False, execution_time_ms=elapsed)

    if start == goal:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResult(
            algorithm="Greedy",
            found=True,
            path=[start],
            explored=[start],
            path_length=0,
            total_cost=0.0,
            nodes_explored=1,
            execution_time_ms=elapsed,
        )

    counter = 0
    h0 = float(manhattan_distance(start, goal))
    pq: List[Tuple[float, int, Coord]] = [(h0, counter, start)]
    visited: Set[Coord] = {start}
    parent: Dict[Coord, Coord] = {start: None}
    explored: List[Coord] = []

    while pq:
        _, _, current = heapq.heappop(pq)
        explored.append(current)

        if current == goal:
            path = reconstruct_path(parent, start, goal)
            total_cost = sum(warehouse.get_move_cost(cell) for cell in path[1:])
            elapsed = (time.perf_counter() - t0) * 1000.0
            return SearchResult(
                algorithm="Greedy",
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
                h_val = float(manhattan_distance(neighbor, goal))
                counter += 1
                heapq.heappush(pq, (h_val, counter, neighbor))

    elapsed = (time.perf_counter() - t0) * 1000.0
    return SearchResult(
        algorithm="Greedy",
        found=False,
        explored=explored,
        nodes_explored=len(explored),
        execution_time_ms=elapsed,
    )
