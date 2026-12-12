"""
algorithms/ucs.py
Uniform Cost Search (UCS) implementation using a min-heap priority queue.
"""

import heapq
import time
from typing import Dict, List, Set, Tuple

from algorithms import Coord, SearchResult, reconstruct_path


def ucs_search(warehouse, start: Coord, goal: Coord) -> SearchResult:
    t0 = time.perf_counter()

    if not warehouse.is_traversable(start) or not warehouse.is_traversable(goal):
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResult(algorithm="UCS", found=False, execution_time_ms=elapsed)

    if start == goal:
        elapsed = (time.perf_counter() - t0) * 1000.0
        return SearchResult(
            algorithm="UCS",
            found=True,
            path=[start],
            explored=[start],
            path_length=0,
            total_cost=0.0,
            nodes_explored=1,
            execution_time_ms=elapsed,
        )

    counter = 0
    pq: List[Tuple[float, int, Coord]] = [(0.0, counter, start)]
    cost_so_far: Dict[Coord, float] = {start: 0.0}
    parent: Dict[Coord, Coord] = {start: None}
    closed: Set[Coord] = set()
    explored: List[Coord] = []

    while pq:
        g_cost, _, current = heapq.heappop(pq)
        if current in closed:
            continue

        closed.add(current)
        explored.append(current)

        if current == goal:
            path = reconstruct_path(parent, start, goal)
            elapsed = (time.perf_counter() - t0) * 1000.0
            return SearchResult(
                algorithm="UCS",
                found=True,
                path=path,
                explored=explored,
                path_length=len(path) - 1,
                total_cost=float(g_cost),
                nodes_explored=len(explored),
                execution_time_ms=elapsed,
            )

        for neighbor in warehouse.get_neighbors(current):
            if neighbor in closed:
                continue
            new_cost = g_cost + warehouse.get_move_cost(neighbor)
            if neighbor not in cost_so_far or new_cost < cost_so_far[neighbor]:
                cost_so_far[neighbor] = new_cost
                parent[neighbor] = current
                counter += 1
                heapq.heappush(pq, (new_cost, counter, neighbor))

    elapsed = (time.perf_counter() - t0) * 1000.0
    return SearchResult(
        algorithm="UCS",
        found=False,
        explored=explored,
        nodes_explored=len(explored),
        execution_time_ms=elapsed,
    )
