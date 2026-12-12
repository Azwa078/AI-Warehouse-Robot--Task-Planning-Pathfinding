"""
algorithms/astar.py
A* Search implementation using f(n) = g(n) + h(n) with admissible Manhattan distance.
"""

import heapq
import time
from typing import Dict, List, Set, Tuple

from algorithms import Coord, SearchResult, manhattan_distance, reconstruct_path


def astar_search(warehouse, start: Coord, goal: Coord) -> SearchResult:
    t0 = time.perf_counter()

    if not warehouse.is_traversable(start) or not warehouse.is_traversable(goal):
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResult(algorithm="A*", found=False, execution_time_ms=elapsed)

    if start == goal:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResult(
            algorithm="A*",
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
    pq: List[Tuple[float, float, int, Coord]] = [(h0, h0, counter, start)]
    g_cost: Dict[Coord, float] = {start: 0.0}
    parent: Dict[Coord, Coord] = {start: None}
    closed: Set[Coord] = set()
    explored: List[Coord] = []

    while pq:
        _, _, _, current = heapq.heappop(pq)
        if current in closed:
            continue

        closed.add(current)
        explored.append(current)

        if current == goal:
            path = reconstruct_path(parent, start, goal)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return SearchResult(
                algorithm="A*",
                found=True,
                path=path,
                explored=explored,
                path_length=len(path) - 1,
                total_cost=float(g_cost[current]),
                nodes_explored=len(explored),
                execution_time_ms=elapsed,
            )

        for neighbor in warehouse.get_neighbors(current):
            if neighbor in closed:
                continue
            tentative_g = g_cost[current] + warehouse.get_move_cost(neighbor)
            if neighbor not in g_cost or tentative_g < g_cost[neighbor]:
                g_cost[neighbor] = tentative_g
                parent[neighbor] = current
                h_val = float(manhattan_distance(neighbor, goal))
                f_val = tentative_g + h_val
                counter += 1
                heapq.heappush(pq, (f_val, h_val, counter, neighbor))

    elapsed = (time.perf_counter() - t0) * 1000.0
    return SearchResult(
        algorithm="A*",
        found=False,
        explored=explored,
        nodes_explored=len(explored),
        execution_time_ms=elapsed,
    )
