export type Coord = [number, number];

export type CellType = '0' | '1' | '5' | 'R' | 'S' | 'C' | 'P' | 'D';

export const GRID_ROWS = 12;
export const GRID_COLS = 16;

export const COST_NORMAL = 1;
export const COST_HIGH_TRAFFIC = 5;
export const MIN_MOVE_COST = 1;

export const INITIAL_BATTERY = 100.0;
export const LOW_BATTERY_THRESHOLD = 20.0;
export const SAFETY_RESERVE = 15.0;
export const BATTERY_DRAIN_NORMAL = 1.5;
export const BATTERY_DRAIN_HIGH_TRAFFIC = 3.5;
export const RECHARGE_RATE_PER_SECOND = 40.0;

export const PATHFINDING_ALGORITHMS = ['BFS', 'UCS', 'A*', 'Greedy'] as const;
export type PathfindingAlgorithm = (typeof PATHFINDING_ALGORITHMS)[number];

export const PRODUCT_SHELVES: Record<string, Coord[]> = {
  Laptop: [
    [3, 2],
    [3, 11],
  ],
  Book: [
    [7, 2],
    [7, 10],
  ],
  Phone: [[10, 3]],
  Headphones: [[5, 13]],
  Tablet: [[9, 13]],
};

export const PRODUCT_SHORT_CODES: Record<string, string> = {
  Laptop: 'LAP',
  Book: 'BOK',
  Phone: 'PHN',
  Headphones: 'HDP',
  Tablet: 'TAB',
};

export const DEFAULT_WAREHOUSE_GRID: CellType[][] = [
  ['1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1'],
  ['1', 'R', '0', '0', '0', '0', '0', '0', '0', '0', '0', '0', '0', '0', 'C', '1'],
  ['1', '0', '1', '1', '0', '1', '1', '0', '1', '1', '0', '1', '1', '0', '0', '1'],
  ['1', '0', 'S', '0', '0', '5', '5', '5', '5', '0', '0', 'S', '0', '0', '0', '1'],
  ['1', '0', '1', '1', '0', '5', '1', '1', '5', '0', '1', '1', '0', '1', '0', '1'],
  ['1', '0', '0', '0', '0', '5', '0', '0', '5', '0', '0', '0', '0', 'S', '0', '1'],
  ['1', '0', '1', '1', '0', '5', '1', '1', '5', '0', '1', '1', '0', '1', '0', '1'],
  ['1', '0', 'S', '0', '0', '5', '5', '5', '5', '0', 'S', '0', '0', '0', '0', '1'],
  ['1', '0', '1', '1', '0', '0', '0', '0', '0', '0', '1', '1', '0', '1', '0', '1'],
  ['1', 'C', '0', '0', '0', '1', '1', '0', '1', '1', '0', '0', '0', 'S', '0', '1'],
  ['1', '0', '0', 'S', '0', '0', '0', 'P', '0', '0', '0', '0', '0', '0', '0', '1'],
  ['1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1', '1'],
];

export function coordKey(pos: Coord): string {
  return `${pos[0]},${pos[1]}`;
}

export function sameCoord(a: Coord | null | undefined, b: Coord | null | undefined): boolean {
  if (!a || !b) return false;
  return a[0] === b[0] && a[1] === b[1];
}

export class Warehouse {
  baseGrid: CellType[][];
  grid: CellType[][];
  rows: number;
  cols: number;
  startPos: Coord = [1, 1];
  packingStation: Coord = [10, 7];
  chargingStations: Coord[] = [];
  shelfToProduct: Map<string, string> = new Map();
  dynamicObstacles: Set<string> = new Set();

  constructor() {
    this.baseGrid = DEFAULT_WAREHOUSE_GRID.map((row) => [...row]);
    this.grid = DEFAULT_WAREHOUSE_GRID.map((row) => [...row]);
    this.rows = this.baseGrid.length;
    this.cols = this.baseGrid[0].length;
    this.scanSpecialCells();
  }

  private scanSpecialCells(): void {
    this.chargingStations = [];
    this.shelfToProduct.clear();

    for (let r = 0; r < this.rows; r++) {
      for (let c = 0; c < this.cols; c++) {
        const cell = this.baseGrid[r][c];
        if (cell === 'R') this.startPos = [r, c];
        else if (cell === 'P') this.packingStation = [r, c];
        else if (cell === 'C') this.chargingStations.push([r, c]);
      }
    }

    for (const [product, coords] of Object.entries(PRODUCT_SHELVES)) {
      for (const coord of coords) {
        if (this.inBounds(coord)) {
          this.shelfToProduct.set(coordKey(coord), product);
        }
      }
    }
  }

  reset(): void {
    this.grid = this.baseGrid.map((row) => [...row]);
    this.dynamicObstacles.clear();
  }

  inBounds(pos: Coord): boolean {
    return pos[0] >= 0 && pos[0] < this.rows && pos[1] >= 0 && pos[1] < this.cols;
  }

  getCellType(pos: Coord): CellType {
    if (!this.inBounds(pos)) return '1';
    if (this.dynamicObstacles.has(coordKey(pos))) return 'D';
    return this.grid[pos[0]][pos[1]];
  }

  isBlocked(pos: Coord): boolean {
    if (!this.inBounds(pos)) return true;
    if (this.dynamicObstacles.has(coordKey(pos))) return true;
    return this.grid[pos[0]][pos[1]] === '1';
  }

  isTraversable(pos: Coord): boolean {
    return !this.isBlocked(pos);
  }

  isValidEndpoint(pos: Coord): { ok: boolean; message: string } {
    if (!this.inBounds(pos)) {
      return { ok: false, message: `Invalid coordinate (${pos[0]}, ${pos[1]}): outside warehouse grid.` };
    }
    if (this.dynamicObstacles.has(coordKey(pos))) {
      return { ok: false, message: `Cannot select (${pos[0]}, ${pos[1]}): blocked by a dynamic obstacle.` };
    }
    if (this.isBlocked(pos)) {
      return { ok: false, message: `Cannot select (${pos[0]}, ${pos[1]}): cell is a wall or blocked shelf.` };
    }
    if (this.baseGrid[pos[0]][pos[1]] === 'S') {
      return { ok: false, message: `Cannot select (${pos[0]}, ${pos[1]}): cell is a product shelf.` };
    }
    return { ok: true, message: `Valid position (${pos[0]}, ${pos[1]}).` };
  }

  getMoveCost(pos: Coord): number {
    return this.getCellType(pos) === '5' ? COST_HIGH_TRAFFIC : COST_NORMAL;
  }

  getNeighbors(pos: Coord): Coord[] {
    const [r, c] = pos;
    const dirs: Coord[] = [
      [r - 1, c],
      [r + 1, c],
      [r, c - 1],
      [r, c + 1],
    ];
    return dirs.filter((nxt) => this.isTraversable(nxt));
  }

  getProductAt(pos: Coord): string | undefined {
    return this.shelfToProduct.get(coordKey(pos));
  }

  getShelvesForProduct(product: string): Coord[] {
    return (PRODUCT_SHELVES[product] ?? []).map((c) => [c[0], c[1]]);
  }

  addDynamicObstacle(pos: Coord, robotPos?: Coord): { ok: boolean; message: string } {
    if (!this.inBounds(pos)) return { ok: false, message: 'Position is outside the warehouse grid.' };
    if (robotPos && sameCoord(pos, robotPos)) {
      return { ok: false, message: "Cannot place obstacle on the robot's current position." };
    }
    const key = coordKey(pos);
    if (this.dynamicObstacles.has(key)) {
      return { ok: false, message: `Dynamic obstacle already exists at (${pos[0]}, ${pos[1]}).` };
    }
    const baseCell = this.baseGrid[pos[0]][pos[1]];
    if (baseCell === '1') return { ok: false, message: `Cell (${pos[0]}, ${pos[1]}) is a permanent wall.` };
    if (baseCell === 'R' || baseCell === 'S' || baseCell === 'C' || baseCell === 'P') {
      return { ok: false, message: `Cannot block special station ${baseCell} at (${pos[0]}, ${pos[1]}).` };
    }
    this.dynamicObstacles.add(key);
    return { ok: true, message: `Dynamic obstacle placed at (${pos[0]}, ${pos[1]}).` };
  }

  toggleDynamicObstacle(pos: Coord, robotPos?: Coord): { ok: boolean; message: string; added: boolean } {
    const key = coordKey(pos);
    if (this.dynamicObstacles.has(key)) {
      this.dynamicObstacles.delete(key);
      return { ok: true, message: `Dynamic obstacle removed from (${pos[0]}, ${pos[1]}).`, added: false };
    }
    const res = this.addDynamicObstacle(pos, robotPos);
    return { ...res, added: res.ok };
  }
}
