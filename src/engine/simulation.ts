import { SearchResult, runPathfinder } from './algorithms';
import { AOStarPlanner, AOStarSummary, TaskStep } from './aostar';
import {
  BATTERY_DRAIN_HIGH_TRAFFIC,
  BATTERY_DRAIN_NORMAL,
  COST_HIGH_TRAFFIC,
  Coord,
  INITIAL_BATTERY,
  LOW_BATTERY_THRESHOLD,
  PathfindingAlgorithm,
  RECHARGE_RATE_PER_SECOND,
  SAFETY_RESERVE,
  Warehouse,
  sameCoord,
} from './warehouse';

export type RobotState = 'IDLE' | 'LOCATING' | 'MOVING' | 'CHARGING' | 'COMPLETED' | 'ERROR';
export type GridClickMode = 'NONE' | 'OBSTACLE' | 'SET_START' | 'SET_END';

export interface SimulationSnapshot {
  gridVersion: number;
  rows: number;
  cols: number;
  robotGridPos: Coord;
  robotPixelPos: [number, number]; // in grid cell units [rowFloat, colFloat]
  robotState: RobotState;
  paused: boolean;
  batteryLevel: number;
  batteryConsumed: number;
  currentTask: string;
  destination: Coord | null;
  startPoint: Coord;
  endPoint: Coord;
  gridClickMode: GridClickMode;
  selectedAlgorithm: PathfindingAlgorithm;
  selectedOrder: string[];
  pendingProducts: string[];
  collectedProducts: string[];
  deliveredProducts: string[];
  currentPath: Coord[];
  exploredCells: Coord[];
  activeObstaclesCount: number;
  totalObstaclesAdded: number;
  recalculations: number;
  lastSearchTimeMs: number;
  lastNodesExplored: number;
  totalNodesExplored: number;
  plannedPathLength: number;
  stepsTaken: number;
  totalMovementCost: number;
  eventLog: string[];
  aoStarSummary: AOStarSummary | null;
  comparisonResults: SearchResult[];
  comparisonPair: [Coord, Coord];
}

export class SimulationController {
  warehouse = new Warehouse();
  startPoint: Coord = [...this.warehouse.startPos] as Coord;
  endPoint: Coord = [...this.warehouse.packingStation] as Coord;
  gridClickMode: GridClickMode = 'NONE';

  robotGridPos: Coord = [...this.warehouse.startPos] as Coord;
  robotPixelPos: [number, number] = [...this.warehouse.startPos] as [number, number];
  robotState: RobotState = 'IDLE';
  paused = false;

  batteryLevel = INITIAL_BATTERY;
  batteryConsumed = 0;

  selectedAlgorithm: PathfindingAlgorithm = 'A*';
  selectedOrder: string[] = ['Laptop', 'Book'];
  pendingProducts: string[] = [];
  collectedProducts: string[] = [];
  deliveredProducts: string[] = [];

  taskQueue: TaskStep[] = [];
  activeTask: TaskStep | null = null;
  locateTimer = 0;

  currentPath: Coord[] = [];
  pathIndex = 0;
  exploredCells: Coord[] = [];
  movingToNextCell = false;
  nextTargetCell: Coord | null = null;
  destination: Coord | null = null;
  currentTask = 'Idle — Add products and start an order';

  totalObstaclesAdded = 0;
  recalculations = 0;
  lastSearchTimeMs = 0;
  lastNodesExplored = 0;
  totalNodesExplored = 0;
  plannedPathLength = 0;
  stepsTaken = 0;
  totalMovementCost = 0;
  gridVersion = 0;

  eventLog: string[] = ['Simulation initialized. Default order: Laptop, Book.'];
  aoStarSummary: AOStarSummary | null = null;
  comparisonResults: SearchResult[] = [];
  comparisonPair: [Coord, Coord] = [this.startPoint, this.endPoint];

  private readonly SPEED_CELLS_PER_SEC = 4.6;

  constructor() {
    this.refreshAOStarPreview();
  }

  private log(msg: string): void {
    this.eventLog = [...this.eventLog.slice(-24), msg];
  }

  private stepDrain(moveCost: number): number {
    return moveCost >= COST_HIGH_TRAFFIC ? BATTERY_DRAIN_HIGH_TRAFFIC : BATTERY_DRAIN_NORMAL;
  }

  private estimatePathDrain(path: Coord[]): number {
    if (path.length <= 1) return 0;
    return path.slice(1).reduce((sum, c) => sum + this.stepDrain(this.warehouse.getMoveCost(c)), 0);
  }

  private canCompleteSafely(pathToDest: Coord[], pathToCharger: Coord[]): boolean {
    if (this.batteryLevel <= LOW_BATTERY_THRESHOLD) return false;
    const totalDrain = this.estimatePathDrain(pathToDest) + this.estimatePathDrain(pathToCharger);
    return this.batteryLevel - totalDrain >= SAFETY_RESERVE;
  }

  private findBestCharger(fromPos: Coord): SearchResult | null {
    let best: SearchResult | null = null;
    for (const ch of this.warehouse.chargingStations) {
      const res = runPathfinder(this.warehouse, this.selectedAlgorithm, fromPos, ch);
      if (res.found && (!best || res.totalCost < best.totalCost)) {
        best = res;
      }
    }
    return best;
  }

  private recordSearch(res: SearchResult): void {
    this.lastSearchTimeMs = res.executionTimeMs;
    this.lastNodesExplored = res.nodesExplored;
    this.totalNodesExplored += res.nodesExplored;
    this.plannedPathLength = res.pathLength;
  }

  refreshAOStarPreview(): void {
    const planner = new AOStarPlanner(this.warehouse, (src, dst) => {
      const res = runPathfinder(this.warehouse, this.selectedAlgorithm, src, dst);
      return res.found ? res.totalCost : Infinity;
    });
    this.aoStarSummary = planner.solve(this.robotGridPos, this.selectedOrder, this.endPoint);
  }

  setGridClickMode(mode: GridClickMode): void {
    if (this.gridClickMode === mode) {
      this.gridClickMode = 'NONE';
      this.log('Grid selection mode disabled.');
    } else {
      this.gridClickMode = mode;
      if (mode === 'SET_START') this.log('Click an available grid cell to set the Starting Point (S).');
      else if (mode === 'SET_END') this.log('Click an available grid cell to set the Ending Point (E).');
      else if (mode === 'OBSTACLE') this.log('Dynamic obstacle placement mode enabled.');
    }
  }

  setAlgorithm(algo: PathfindingAlgorithm): void {
    this.selectedAlgorithm = algo;
    this.log(`Pathfinding algorithm switched to ${algo}.`);
    this.refreshAOStarPreview();
    if (this.robotState === 'MOVING' && this.destination && !this.paused) {
      this.recalculateActiveRoute(`Algorithm changed to ${algo}`);
    } else if (
      (this.robotState === 'IDLE' || this.robotState === 'COMPLETED' || this.robotState === 'ERROR') &&
      sameCoord(this.destination, this.endPoint)
    ) {
      this.updateCustomRoutePreview();
    }
  }

  updateCustomRoutePreview(): SearchResult {
    const res = runPathfinder(this.warehouse, this.selectedAlgorithm, this.startPoint, this.endPoint);
    this.recordSearch(res);
    if (res.found) {
      this.currentPath = res.path;
      this.pathIndex = 0;
      this.exploredCells = res.explored;
      this.destination = [...this.endPoint];
      this.movingToNextCell = false;
      this.nextTargetCell = null;
      this.robotPixelPos = [...this.robotGridPos];
      this.robotState = 'IDLE';
      this.currentTask = `Route (${this.selectedAlgorithm}): (${this.startPoint[0]}, ${this.startPoint[1]}) -> (${this.endPoint[0]}, ${this.endPoint[1]})`;
      this.log(
        `${this.selectedAlgorithm} route updated (${res.pathLength} steps, cost ${res.totalCost}).`
      );
    } else {
      this.currentPath = [];
      this.pathIndex = 0;
      this.exploredCells = res.explored;
      this.destination = [...this.endPoint];
      this.robotState = 'ERROR';
      this.currentTask = `No valid path: (${this.startPoint[0]}, ${this.startPoint[1]}) -> (${this.endPoint[0]}, ${this.endPoint[1]})`;
      this.log(`No valid path exists from (${this.startPoint[0]}, ${this.startPoint[1]}) to (${this.endPoint[0]}, ${this.endPoint[1]})!`);
    }
    return res;
  }

  setStartPoint(pos: Coord): boolean {
    const check = this.warehouse.isValidEndpoint(pos);
    if (!check.ok) {
      this.log(check.message);
      return false;
    }
    this.startPoint = [...pos];
    this.taskQueue = [];
    this.activeTask = null;
    this.paused = false;
    this.robotGridPos = [...pos];
    this.robotPixelPos = [...pos];
    this.movingToNextCell = false;
    this.nextTargetCell = null;
    this.robotState = 'IDLE';
    this.comparisonPair = [this.startPoint, this.endPoint];
    this.refreshAOStarPreview();
    this.updateCustomRoutePreview();
    this.gridClickMode = 'NONE';
    return true;
  }

  setEndPoint(pos: Coord): boolean {
    const check = this.warehouse.isValidEndpoint(pos);
    if (!check.ok) {
      this.log(check.message);
      return false;
    }
    this.endPoint = [...pos];
    this.comparisonPair = [this.startPoint, this.endPoint];
    this.gridClickMode = 'NONE';

    if (
      this.robotState === 'MOVING' ||
      this.robotState === 'LOCATING' ||
      this.robotState === 'CHARGING' ||
      this.paused
    ) {
      if (this.activeTask && this.activeTask.action === 'NAVIGATE_END') {
        this.activeTask.targetPos = [...pos];
        this.activeTask.description = `Move to Ending Point (${pos[0]}, ${pos[1]})`;
        this.destination = [...pos];
        this.currentTask = this.activeTask.description;
        if (this.robotState === 'MOVING') {
          this.recalculateActiveRoute(`Ending point changed to (${pos[0]}, ${pos[1]})`);
        }
      } else {
        const updatedQueue = this.taskQueue.filter((step) => step.action !== 'NAVIGATE_END');
        if (!sameCoord(pos, this.warehouse.packingStation)) {
          updatedQueue.push({
            action: 'NAVIGATE_END',
            targetPos: [...pos],
            description: `Move to Ending Point (${pos[0]}, ${pos[1]})`,
            estimatedCost: 0,
          });
        }
        this.taskQueue = updatedQueue;
        this.log(`Final Ending Point updated to (${pos[0]}, ${pos[1]}).`);
      }
      this.refreshAOStarPreview();
      return true;
    }

    if (this.robotState === 'COMPLETED' || this.robotState === 'ERROR') {
      this.robotGridPos = [...this.startPoint];
      this.robotPixelPos = [...this.startPoint];
    }

    this.taskQueue = [];
    this.activeTask = null;
    this.paused = false;
    this.movingToNextCell = false;
    this.nextTargetCell = null;
    this.refreshAOStarPreview();
    this.updateCustomRoutePreview();
    return true;
  }

  runDirectRoute(): void {
    const res = this.updateCustomRoutePreview();
    if (!res.found) return;
    this.taskQueue = [];
    this.activeTask = {
      action: 'NAVIGATE_END',
      targetPos: [...this.endPoint],
      description: `Navigate to Ending Point (${this.endPoint[0]}, ${this.endPoint[1]})`,
      estimatedCost: res.totalCost,
    };
    this.robotState = res.path.length <= 1 ? 'COMPLETED' : 'MOVING';
    if (res.path.length <= 1) {
      this.currentTask = `Completed at Ending Point (${this.endPoint[0]}, ${this.endPoint[1]})!`;
    }
    this.paused = false;
  }

  toggleProduct(product: string): void {
    if ((this.robotState === 'MOVING' || this.robotState === 'LOCATING' || this.robotState === 'CHARGING') && !this.paused) {
      this.log('Pause or Reset simulation before modifying the active order.');
      return;
    }
    if (this.selectedOrder.includes(product)) {
      this.selectedOrder = this.selectedOrder.filter((p) => p !== product);
    } else {
      this.selectedOrder = [...this.selectedOrder, product];
    }
    this.refreshAOStarPreview();
  }

  clearOrder(): void {
    if ((this.robotState === 'MOVING' || this.robotState === 'LOCATING' || this.robotState === 'CHARGING') && !this.paused) {
      this.log('Pause or Reset simulation before clearing the order.');
      return;
    }
    this.selectedOrder = [];
    this.refreshAOStarPreview();
    this.log('Order cleared. Robot will navigate directly from Starting Point to Ending Point.');
  }

  startOrder(): boolean {
    if (this.robotState === 'COMPLETED' || this.robotState === 'ERROR') {
      this.currentPath = [];
      this.pathIndex = 0;
      this.exploredCells = [];
      this.deliveredProducts = [];
      this.robotGridPos = [...this.startPoint];
      this.robotPixelPos = [...this.startPoint];
    }

    this.paused = false;
    this.taskQueue = [];
    this.activeTask = null;
    this.pendingProducts = [...this.selectedOrder];
    this.collectedProducts = [];
    this.deliveredProducts = [];

    this.refreshAOStarPreview();
    if (!this.aoStarSummary || !this.aoStarSummary.found || this.aoStarSummary.steps.length === 0) {
      this.robotState = 'ERROR';
      this.currentTask = `Error: Unreachable (${this.endPoint[0]}, ${this.endPoint[1]})`;
      this.log('AO* could not find a valid task plan (destination unreachable).');
      return false;
    }

    this.taskQueue = [...this.aoStarSummary.steps];
    this.log(
      `AO* selected plan: ${this.aoStarSummary.selectedPlanLabel} (est. cost=${this.aoStarSummary.totalEstimatedCost.toFixed(1)}, expanded=${this.aoStarSummary.nodesExpanded} nodes).`
    );
    return this.dispatchNextTask();
  }

  private dispatchNextTask(): boolean {
    if (this.taskQueue.length === 0) {
      this.activeTask = null;
      this.currentPath = [];
      this.pathIndex = 0;
      this.destination = [...this.endPoint];
      this.robotState = 'COMPLETED';
      this.currentTask = `Completed at Ending Point (${this.endPoint[0]}, ${this.endPoint[1]})!`;
      this.log(
        `Simulation completed! Robot arrived at Ending Point (${this.endPoint[0]}, ${this.endPoint[1]}).`
      );
      return true;
    }

    const step = this.taskQueue.shift()!;
    this.activeTask = step;

    if (step.action === 'LOCATE') {
      this.robotState = 'LOCATING';
      this.currentTask = step.description;
      this.destination = [...step.targetPos];
      this.locateTimer = 0.25;
      this.log(`Task: ${step.description}`);
      return true;
    }

    const res = runPathfinder(this.warehouse, this.selectedAlgorithm, this.robotGridPos, step.targetPos);
    if (!res.found) {
      this.robotState = 'ERROR';
      this.currentPath = [];
      this.destination = null;
      this.currentTask = `Unreachable: (${step.targetPos[0]}, ${step.targetPos[1]})`;
      this.log(`No valid path to (${step.targetPos[0]}, ${step.targetPos[1]})!`);
      return false;
    }

    this.recordSearch(res);

    if (step.action !== 'RECHARGE') {
      const chargerRes = this.findBestCharger(step.targetPos);
      const safe = chargerRes !== null && this.canCompleteSafely(res.path, chargerRes.path);
      if (!safe) {
        this.interruptForCharging(step);
        return true;
      }
    }

    this.currentPath = res.path;
    this.pathIndex = 0;
    this.exploredCells = res.explored;
    this.destination = [...step.targetPos];
    this.movingToNextCell = false;
    this.nextTargetCell = null;
    this.robotPixelPos = [...this.robotGridPos];
    this.robotState = 'MOVING';
    this.currentTask = step.description;

    if (res.path.length <= 1) {
      this.completeActiveNavigationTask();
    }
    return true;
  }

  private interruptForCharging(pushBackStep: TaskStep | null): void {
    if (pushBackStep) {
      this.taskQueue.unshift(pushBackStep);
    }
    const chargerRes = this.findBestCharger(this.robotGridPos);
    if (!chargerRes || !chargerRes.found) {
      this.robotState = 'ERROR';
      this.currentPath = [];
      this.currentTask = 'Battery critical: Charger unreachable!';
      this.log('Low battery and no reachable charging station!');
      return;
    }

    this.recordSearch(chargerRes);
    const chargerPos = chargerRes.path[chargerRes.path.length - 1];
    this.activeTask = {
      action: 'RECHARGE',
      targetPos: chargerPos,
      description: `Low Battery (${this.batteryLevel.toFixed(0)}%) -> Routing to Charger (${chargerPos[0]}, ${chargerPos[1]})`,
      estimatedCost: chargerRes.totalCost,
    };
    this.currentPath = chargerRes.path;
    this.pathIndex = 0;
    this.exploredCells = chargerRes.explored;
    this.destination = [...chargerPos];
    this.movingToNextCell = false;
    this.nextTargetCell = null;
    this.robotPixelPos = [...this.robotGridPos];
    this.robotState = 'MOVING';
    this.currentTask = this.activeTask.description;
    this.log(
      `Battery reserve insufficient (${this.batteryLevel.toFixed(1)}%). Interrupting task to recharge at (${chargerPos[0]}, ${chargerPos[1]}).`
    );
  }

  triggerManualRecharge(): void {
    if (this.robotState === 'CHARGING') return;
    const atCharger = this.warehouse.chargingStations.some((c) => sameCoord(c, this.robotGridPos));
    if (atCharger) {
      this.robotState = 'CHARGING';
      this.currentTask = 'Recharging at station...';
      this.log('Robot is already at a charging station. Recharging to 100%.');
      return;
    }
    const pushBack = this.activeTask && this.activeTask.action !== 'RECHARGE' ? this.activeTask : null;
    this.paused = false;
    this.interruptForCharging(pushBack);
  }

  recalculateActiveRoute(reason: string): boolean {
    if (!this.destination) return false;
    this.movingToNextCell = false;
    this.nextTargetCell = null;

    const res = runPathfinder(this.warehouse, this.selectedAlgorithm, this.robotGridPos, this.destination);
    this.recalculations += 1;

    if (!res.found) {
      this.currentPath = [];
      this.pathIndex = 0;
      this.robotState = 'ERROR';
      this.currentTask = 'Blocked — No valid path!';
      this.log(`${reason}: Destination (${this.destination[0]}, ${this.destination[1]}) is now unreachable!`);
      return false;
    }

    this.recordSearch(res);
    this.currentPath = res.path;
    this.pathIndex = 0;
    this.exploredCells = res.explored;
    this.robotPixelPos = [...this.robotGridPos];
    this.log(
      `${reason}: Recalculated ${this.selectedAlgorithm} route (${res.pathLength} steps, cost=${res.totalCost}).`
    );
    return true;
  }

  private completeActiveNavigationTask(): void {
    if (!this.activeTask) return;
    const action = this.activeTask.action;

    if (action === 'COLLECT' && this.activeTask.product) {
      const prod = this.activeTask.product;
      this.pendingProducts = this.pendingProducts.filter((p) => p !== prod);
      if (!this.collectedProducts.includes(prod)) {
        this.collectedProducts = [...this.collectedProducts, prod];
      }
      this.log(`Collected ${prod} at (${this.robotGridPos[0]}, ${this.robotGridPos[1]}).`);
      this.dispatchNextTask();
    } else if (action === 'DELIVER') {
      if (this.collectedProducts.length > 0) {
        this.deliveredProducts = Array.from(new Set([...this.deliveredProducts, ...this.collectedProducts]));
        this.collectedProducts = [];
        this.log('Delivered collected products to Packing Station.');
      } else {
        this.log(`Arrived at Packing Station (${this.robotGridPos[0]}, ${this.robotGridPos[1]}).`);
      }
      this.dispatchNextTask();
    } else if (action === 'NAVIGATE_END') {
      this.log(`Reached Ending Point (${this.robotGridPos[0]}, ${this.robotGridPos[1]}).`);
      this.dispatchNextTask();
    } else if (action === 'RECHARGE') {
      this.currentPath = [];
      this.pathIndex = 0;
      this.destination = null;
      this.robotState = 'CHARGING';
      this.currentTask = `Recharging at (${this.robotGridPos[0]}, ${this.robotGridPos[1]})...`;
      this.log(`Arrived at charging station (${this.robotGridPos[0]}, ${this.robotGridPos[1]}). Recharging...`);
    }
  }

  togglePause(): void {
    if (this.paused) {
      this.paused = false;
      this.log('Simulation resumed.');
    } else if (this.robotState === 'MOVING' || this.robotState === 'LOCATING' || this.robotState === 'CHARGING') {
      this.paused = true;
      this.log('Simulation paused.');
    }
  }

  reset(): void {
    this.warehouse.reset();
    this.gridVersion += 1;
    this.startPoint = [...this.warehouse.startPos] as Coord;
    this.endPoint = [...this.warehouse.packingStation] as Coord;
    this.gridClickMode = 'NONE';
    this.comparisonPair = [this.startPoint, this.endPoint];
    this.robotGridPos = [...this.startPoint];
    this.robotPixelPos = [...this.startPoint];
    this.robotState = 'IDLE';
    this.paused = false;
    this.batteryLevel = INITIAL_BATTERY;
    this.batteryConsumed = 0;
    this.pendingProducts = [];
    this.collectedProducts = [];
    this.deliveredProducts = [];
    this.taskQueue = [];
    this.activeTask = null;
    this.currentPath = [];
    this.pathIndex = 0;
    this.exploredCells = [];
    this.movingToNextCell = false;
    this.nextTargetCell = null;
    this.destination = null;
    this.currentTask = 'Idle — Add products and start an order';
    this.totalObstaclesAdded = 0;
    this.recalculations = 0;
    this.lastSearchTimeMs = 0;
    this.lastNodesExplored = 0;
    this.totalNodesExplored = 0;
    this.plannedPathLength = 0;
    this.stepsTaken = 0;
    this.totalMovementCost = 0;
    this.refreshAOStarPreview();
    this.log('Simulation reset to initial warehouse state.');
  }

  handleGridClick(cellPos: Coord, forceObstacle = false): void {
    if (!forceObstacle) {
      if (this.gridClickMode === 'SET_START') {
        this.setStartPoint(cellPos);
        return;
      }
      if (this.gridClickMode === 'SET_END') {
        this.setEndPoint(cellPos);
        return;
      }
    }

    const res = this.warehouse.toggleDynamicObstacle(cellPos, this.robotGridPos);
    if (res.ok) {
      this.gridVersion += 1;
      if (res.added) this.totalObstaclesAdded += 1;
    }
    this.log(res.message);

    const remainingBlocked =
      this.currentPath.length > this.pathIndex + 1 &&
      this.currentPath.slice(this.pathIndex + 1).some((c) => this.warehouse.isBlocked(c));

    if (res.ok && this.robotState === 'MOVING' && remainingBlocked) {
      this.recalculateActiveRoute('Dynamic obstacle detected on route');
    } else if (
      res.ok &&
      (this.robotState === 'IDLE' || this.robotState === 'ERROR') &&
      sameCoord(this.destination, this.endPoint)
    ) {
      this.updateCustomRoutePreview();
    }
  }

  dropObstacleAhead(): void {
    let target: Coord | null = null;
    if (this.currentPath.length > this.pathIndex + 1) {
      for (const candidate of this.currentPath.slice(this.pathIndex + 1)) {
        const res = this.warehouse.addDynamicObstacle(candidate, this.robotGridPos);
        if (res.ok) {
          target = candidate;
          this.totalObstaclesAdded += 1;
          this.gridVersion += 1;
          this.log(res.message);
          break;
        }
      }
    }
    if (!target) {
      for (const n of this.warehouse.getNeighbors(this.robotGridPos)) {
        const res = this.warehouse.addDynamicObstacle(n, this.robotGridPos);
        if (res.ok) {
          target = n;
          this.totalObstaclesAdded += 1;
          this.gridVersion += 1;
          this.log(res.message);
          break;
        }
      }
    }
    if (!target) {
      this.log('No eligible open cell available to place a dynamic obstacle.');
      return;
    }
    if (
      this.robotState === 'MOVING' &&
      this.currentPath.slice(this.pathIndex + 1).some((c) => this.warehouse.isBlocked(c))
    ) {
      this.recalculateActiveRoute(`Obstacle dropped ahead at (${target[0]}, ${target[1]})`);
    }
  }

  runComparison(): SearchResult[] {
    this.comparisonPair = [this.startPoint, this.endPoint];
    this.comparisonResults = (['BFS', 'UCS', 'A*', 'Greedy'] as PathfindingAlgorithm[]).map((algo) =>
      runPathfinder(this.warehouse, algo, this.startPoint, this.endPoint)
    );
    return this.comparisonResults;
  }

  update(dtSeconds: number): void {
    if (this.paused) return;

    if (this.robotState === 'LOCATING') {
      this.locateTimer -= dtSeconds;
      if (this.locateTimer <= 0) {
        this.dispatchNextTask();
      }
      return;
    }

    if (this.robotState === 'CHARGING') {
      this.batteryLevel = Math.min(100, this.batteryLevel + RECHARGE_RATE_PER_SECOND * dtSeconds);
      if (this.batteryLevel >= 100) {
        this.log('Battery recharged to 100%. Resuming unfinished tasks.');
        this.dispatchNextTask();
      }
      return;
    }

    if (this.robotState !== 'MOVING') return;

    if (!this.movingToNextCell) {
      if (this.pathIndex + 1 >= this.currentPath.length) {
        this.completeActiveNavigationTask();
        return;
      }

      const nextCell = this.currentPath[this.pathIndex + 1];
      if (this.warehouse.isBlocked(nextCell)) {
        if (!this.recalculateActiveRoute('Blocked cell detected ahead')) return;
        if (this.pathIndex + 1 >= this.currentPath.length) {
          this.completeActiveNavigationTask();
          return;
        }
      }

      if (this.activeTask && this.activeTask.action !== 'RECHARGE' && this.batteryLevel <= LOW_BATTERY_THRESHOLD) {
        this.interruptForCharging(this.activeTask);
        return;
      }

      this.nextTargetCell = this.currentPath[this.pathIndex + 1];
      this.movingToNextCell = true;
    }

    if (this.movingToNextCell && this.nextTargetCell) {
      const dr = this.nextTargetCell[0] - this.robotPixelPos[0];
      const dc = this.nextTargetCell[1] - this.robotPixelPos[1];
      const dist = Math.hypot(dr, dc);
      const stepDist = this.SPEED_CELLS_PER_SEC * dtSeconds;

      if (dist <= stepDist || dist === 0) {
        this.robotPixelPos = [this.nextTargetCell[0], this.nextTargetCell[1]];
        this.robotGridPos = [this.nextTargetCell[0], this.nextTargetCell[1]];
        this.pathIndex += 1;
        this.movingToNextCell = false;
        const arrived = this.nextTargetCell;
        this.nextTargetCell = null;

        const moveCost = this.warehouse.getMoveCost(arrived);
        const drain = this.stepDrain(moveCost);
        const actualDrain = Math.min(this.batteryLevel, drain);
        this.batteryLevel = Math.max(0, this.batteryLevel - drain);
        this.batteryConsumed += actualDrain;
        this.stepsTaken += 1;
        this.totalMovementCost += moveCost;

        if (this.pathIndex + 1 >= this.currentPath.length) {
          this.completeActiveNavigationTask();
        }
      } else {
        this.robotPixelPos = [
          this.robotPixelPos[0] + (dr / dist) * stepDist,
          this.robotPixelPos[1] + (dc / dist) * stepDist,
        ];
      }
    }
  }

  getSnapshot(): SimulationSnapshot {
    return {
      gridVersion: this.gridVersion,
      rows: this.warehouse.rows,
      cols: this.warehouse.cols,
      robotGridPos: [...this.robotGridPos],
      robotPixelPos: [...this.robotPixelPos],
      robotState: this.robotState,
      paused: this.paused,
      batteryLevel: this.batteryLevel,
      batteryConsumed: this.batteryConsumed,
      currentTask: this.currentTask,
      destination: this.destination ? [...this.destination] : null,
      startPoint: [...this.startPoint],
      endPoint: [...this.endPoint],
      gridClickMode: this.gridClickMode,
      selectedAlgorithm: this.selectedAlgorithm,
      selectedOrder: [...this.selectedOrder],
      pendingProducts: [...this.pendingProducts],
      collectedProducts: [...this.collectedProducts],
      deliveredProducts: [...this.deliveredProducts],
      currentPath: [...this.currentPath],
      exploredCells: [...this.exploredCells],
      activeObstaclesCount: this.warehouse.dynamicObstacles.size,
      totalObstaclesAdded: this.totalObstaclesAdded,
      recalculations: this.recalculations,
      lastSearchTimeMs: this.lastSearchTimeMs,
      lastNodesExplored: this.lastNodesExplored,
      totalNodesExplored: this.totalNodesExplored,
      plannedPathLength: this.plannedPathLength,
      stepsTaken: this.stepsTaken,
      totalMovementCost: this.totalMovementCost,
      eventLog: [...this.eventLog],
      aoStarSummary: this.aoStarSummary,
      comparisonResults: [...this.comparisonResults],
      comparisonPair: [[...this.comparisonPair[0]], [...this.comparisonPair[1]]],
    };
  }
}
