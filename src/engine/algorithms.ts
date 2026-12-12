import { Coord, MIN_MOVE_COST, PathfindingAlgorithm, Warehouse, coordKey, sameCoord } from './warehouse';

export interface SearchResult {
  algorithm: PathfindingAlgorithm;
  found: boolean;
  path: Coord[];
  explored: Coord[];
  pathLength: number;
  totalCost: number;
  nodesExplored: number;
  executionTimeMs: number;
}

export function manhattanDistance(a: Coord, b: Coord): number {
  return (Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1])) * MIN_MOVE_COST;
}

function reconstructPath(parent: Map<string, Coord | null>, start: Coord, goal: Coord): Coord[] {
  const path: Coord[] = [];
  let current: Coord | null | undefined = goal;
  while (current) {
    path.push(current);
    if (sameCoord(current, start)) break;
    current = parent.get(coordKey(current));
  }
  path.reverse();
  return path;
}

class MinHeap<T> {
  private items: T[] = [];
  constructor(private compare: (a: T, b: T) => number) {}

  get size(): number {
    return this.items.length;
  }

  push(val: T): void {
    this.items.push(val);
    let idx = this.items.length - 1;
    while (idx > 0) {
      const parent = (idx - 1) >> 1;
      if (this.compare(this.items[idx], this.items[parent]) < 0) {
        [this.items[idx], this.items[parent]] = [this.items[parent], this.items[idx]];
        idx = parent;
      } else {
        break;
      }
    }
  }

  pop(): T | undefined {
    if (this.items.length === 0) return undefined;
    const top = this.items[0];
    const last = this.items.pop()!;
    if (this.items.length > 0) {
      this.items[0] = last;
      let idx = 0;
      const n = this.items.length;
      while (true) {
        let best = idx;
        const left = 2 * idx + 1;
        const right = 2 * idx + 2;
        if (left < n && this.compare(this.items[left], this.items[best]) < 0) best = left;
        if (right < n && this.compare(this.items[right], this.items[best]) < 0) best = right;
        if (best === idx) break;
        [this.items[idx], this.items[best]] = [this.items[best], this.items[idx]];
        idx = best;
      }
    }
    return top;
  }
}

export function bfsSearch(warehouse: Warehouse, start: Coord, goal: Coord): SearchResult {
  const t0 = performance.now();
  if (!warehouse.isTraversable(start) || !warehouse.isTraversable(goal)) {
    return {
      algorithm: 'BFS',
      found: false,
      path: [],
      explored: [],
      pathLength: 0,
      totalCost: 0,
      nodesExplored: 0,
      executionTimeMs: performance.now() - t0,
    };
  }
  if (sameCoord(start, goal)) {
    return {
      algorithm: 'BFS',
      found: true,
      path: [start],
      explored: [start],
      pathLength: 0,
      totalCost: 0,
      nodesExplored: 1,
      executionTimeMs: performance.now() - t0,
    };
  }

  const queue: Coord[] = [start];
  let head = 0;
  const visited = new Set<string>([coordKey(start)]);
  const parent = new Map<string, Coord | null>([[coordKey(start), null]]);
  const explored: Coord[] = [];

  while (head < queue.length) {
    const current = queue[head++];
    explored.push(current);

    if (sameCoord(current, goal)) {
      const path = reconstructPath(parent, start, goal);
      const totalCost = path.slice(1).reduce((sum, c) => sum + warehouse.getMoveCost(c), 0);
      return {
        algorithm: 'BFS',
        found: true,
        path,
        explored,
        pathLength: path.length - 1,
        totalCost,
        nodesExplored: explored.length,
        executionTimeMs: performance.now() - t0,
      };
    }

    for (const neighbor of warehouse.getNeighbors(current)) {
      const k = coordKey(neighbor);
      if (!visited.has(k)) {
        visited.add(k);
        parent.set(k, current);
        queue.push(neighbor);
      }
    }
  }

  return {
    algorithm: 'BFS',
    found: false,
    path: [],
    explored,
    pathLength: 0,
    totalCost: 0,
    nodesExplored: explored.length,
    executionTimeMs: performance.now() - t0,
  };
}

export function ucsSearch(warehouse: Warehouse, start: Coord, goal: Coord): SearchResult {
  const t0 = performance.now();
  if (!warehouse.isTraversable(start) || !warehouse.isTraversable(goal)) {
    return {
      algorithm: 'UCS',
      found: false,
      path: [],
      explored: [],
      pathLength: 0,
      totalCost: 0,
      nodesExplored: 0,
      executionTimeMs: performance.now() - t0,
    };
  }
  if (sameCoord(start, goal)) {
    return {
      algorithm: 'UCS',
      found: true,
      path: [start],
      explored: [start],
      pathLength: 0,
      totalCost: 0,
      nodesExplored: 1,
      executionTimeMs: performance.now() - t0,
    };
  }

  let seq = 0;
  const pq = new MinHeap<{ g: number; seq: number; pos: Coord }>((a, b) =>
    a.g !== b.g ? a.g - b.g : a.seq - b.seq
  );
  pq.push({ g: 0, seq: seq++, pos: start });

  const costSoFar = new Map<string, number>([[coordKey(start), 0]]);
  const parent = new Map<string, Coord | null>([[coordKey(start), null]]);
  const closed = new Set<string>();
  const explored: Coord[] = [];

  while (pq.size > 0) {
    const { g, pos: current } = pq.pop()!;
    const ck = coordKey(current);
    if (closed.has(ck)) continue;
    closed.add(ck);
    explored.push(current);

    if (sameCoord(current, goal)) {
      const path = reconstructPath(parent, start, goal);
      return {
        algorithm: 'UCS',
        found: true,
        path,
        explored,
        pathLength: path.length - 1,
        totalCost: g,
        nodesExplored: explored.length,
        executionTimeMs: performance.now() - t0,
      };
    }

    for (const neighbor of warehouse.getNeighbors(current)) {
      const nk = coordKey(neighbor);
      if (closed.has(nk)) continue;
      const newCost = g + warehouse.getMoveCost(neighbor);
      const prev = costSoFar.get(nk);
      if (prev === undefined || newCost < prev) {
        costSoFar.set(nk, newCost);
        parent.set(nk, current);
        pq.push({ g: newCost, seq: seq++, pos: neighbor });
      }
    }
  }

  return {
    algorithm: 'UCS',
    found: false,
    path: [],
    explored,
    pathLength: 0,
    totalCost: 0,
    nodesExplored: explored.length,
    executionTimeMs: performance.now() - t0,
  };
}

export function astarSearch(warehouse: Warehouse, start: Coord, goal: Coord): SearchResult {
  const t0 = performance.now();
  if (!warehouse.isTraversable(start) || !warehouse.isTraversable(goal)) {
    return {
      algorithm: 'A*',
      found: false,
      path: [],
      explored: [],
      pathLength: 0,
      totalCost: 0,
      nodesExplored: 0,
      executionTimeMs: performance.now() - t0,
    };
  }
  if (sameCoord(start, goal)) {
    return {
      algorithm: 'A*',
      found: true,
      path: [start],
      explored: [start],
      pathLength: 0,
      totalCost: 0,
      nodesExplored: 1,
      executionTimeMs: performance.now() - t0,
    };
  }

  let seq = 0;
  const h0 = manhattanDistance(start, goal);
  const pq = new MinHeap<{ f: number; h: number; seq: number; pos: Coord }>((a, b) =>
    a.f !== b.f ? a.f - b.f : a.h !== b.h ? a.h - b.h : a.seq - b.seq
  );
  pq.push({ f: h0, h: h0, seq: seq++, pos: start });

  const gCost = new Map<string, number>([[coordKey(start), 0]]);
  const parent = new Map<string, Coord | null>([[coordKey(start), null]]);
  const closed = new Set<string>();
  const explored: Coord[] = [];

  while (pq.size > 0) {
    const { pos: current } = pq.pop()!;
    const ck = coordKey(current);
    if (closed.has(ck)) continue;
    closed.add(ck);
    explored.push(current);

    if (sameCoord(current, goal)) {
      const path = reconstructPath(parent, start, goal);
      return {
        algorithm: 'A*',
        found: true,
        path,
        explored,
        pathLength: path.length - 1,
        totalCost: gCost.get(ck) ?? 0,
        nodesExplored: explored.length,
        executionTimeMs: performance.now() - t0,
      };
    }

    const curG = gCost.get(ck) ?? 0;
    for (const neighbor of warehouse.getNeighbors(current)) {
      const nk = coordKey(neighbor);
      if (closed.has(nk)) continue;
      const tentativeG = curG + warehouse.getMoveCost(neighbor);
      const prevG = gCost.get(nk);
      if (prevG === undefined || tentativeG < prevG) {
        gCost.set(nk, tentativeG);
        parent.set(nk, current);
        const hVal = manhattanDistance(neighbor, goal);
        pq.push({ f: tentativeG + hVal, h: hVal, seq: seq++, pos: neighbor });
      }
    }
  }

  return {
    algorithm: 'A*',
    found: false,
    path: [],
    explored,
    pathLength: 0,
    totalCost: 0,
    nodesExplored: explored.length,
    executionTimeMs: performance.now() - t0,
  };
}

export function greedySearch(warehouse: Warehouse, start: Coord, goal: Coord): SearchResult {
  const t0 = performance.now();
  if (!warehouse.isTraversable(start) || !warehouse.isTraversable(goal)) {
    return {
      algorithm: 'Greedy',
      found: false,
      path: [],
      explored: [],
      pathLength: 0,
      totalCost: 0,
      nodesExplored: 0,
      executionTimeMs: performance.now() - t0,
    };
  }
  if (sameCoord(start, goal)) {
    return {
      algorithm: 'Greedy',
      found: true,
      path: [start],
      explored: [start],
      pathLength: 0,
      totalCost: 0,
      nodesExplored: 1,
      executionTimeMs: performance.now() - t0,
    };
  }

  let seq = 0;
  const pq = new MinHeap<{ h: number; seq: number; pos: Coord }>((a, b) =>
    a.h !== b.h ? a.h - b.h : a.seq - b.seq
  );
  pq.push({ h: manhattanDistance(start, goal), seq: seq++, pos: start });

  const visited = new Set<string>([coordKey(start)]);
  const parent = new Map<string, Coord | null>([[coordKey(start), null]]);
  const explored: Coord[] = [];

  while (pq.size > 0) {
    const { pos: current } = pq.pop()!;
    explored.push(current);

    if (sameCoord(current, goal)) {
      const path = reconstructPath(parent, start, goal);
      const totalCost = path.slice(1).reduce((sum, c) => sum + warehouse.getMoveCost(c), 0);
      return {
        algorithm: 'Greedy',
        found: true,
        path,
        explored,
        pathLength: path.length - 1,
        totalCost,
        nodesExplored: explored.length,
        executionTimeMs: performance.now() - t0,
      };
    }

    for (const neighbor of warehouse.getNeighbors(current)) {
      const nk = coordKey(neighbor);
      if (!visited.has(nk)) {
        visited.add(nk);
        parent.set(nk, current);
        pq.push({ h: manhattanDistance(neighbor, goal), seq: seq++, pos: neighbor });
      }
    }
  }

  return {
    algorithm: 'Greedy',
    found: false,
    path: [],
    explored,
    pathLength: 0,
    totalCost: 0,
    nodesExplored: explored.length,
    executionTimeMs: performance.now() - t0,
  };
}

export function runPathfinder(
  warehouse: Warehouse,
  algorithm: PathfindingAlgorithm,
  start: Coord,
  goal: Coord
): SearchResult {
  if (algorithm === 'BFS') return bfsSearch(warehouse, start, goal);
  if (algorithm === 'UCS') return ucsSearch(warehouse, start, goal);
  if (algorithm === 'Greedy') return greedySearch(warehouse, start, goal);
  return astarSearch(warehouse, start, goal);
}

export const ALGORITHM_EXPLANATIONS = [
  {
    title: 'BFS vs UCS',
    body: 'BFS explores level-by-level and minimizes step count assuming equal edge weights. UCS uses a priority queue ordered by cumulative cost g(n), so it avoids cost-5 high-traffic aisles whenever a cheaper open-floor detour exists.',
  },
  {
    title: 'UCS vs A*',
    body: 'Both UCS and A* guarantee optimal lowest-cost paths when the heuristic is admissible. UCS expands uniformly in all directions using g(n), whereas A* adds Manhattan distance h(n) to guide search toward the goal and typically explores far fewer nodes.',
  },
  {
    title: 'A* vs Greedy Best-First',
    body: 'A* minimizes f(n) = g(n) + h(n), balancing cost-so-far with estimated remaining cost to guarantee optimality. Greedy Best-First uses only h(n), rushing toward the goal and often cutting through high-traffic zones or taking costlier detours.',
  },
  {
    title: 'Path Length vs Movement Cost',
    body: 'Path length counts discrete grid steps (edges). Movement cost sums actual cell traversal weights (1 for open floor, 5 for high-traffic). A shorter path through high-traffic cells can have a much higher movement cost than a longer open-floor route.',
  },
];
