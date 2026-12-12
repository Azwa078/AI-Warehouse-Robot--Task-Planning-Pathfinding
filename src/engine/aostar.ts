import { astarSearch, manhattanDistance } from './algorithms';
import { Coord, PRODUCT_SHELVES, Warehouse, sameCoord } from './warehouse';

export interface TaskStep {
  action: 'LOCATE' | 'COLLECT' | 'DELIVER' | 'NAVIGATE_END' | 'RECHARGE';
  targetPos: Coord;
  description: string;
  product?: string;
  estimatedCost: number;
}

interface AOHyperarc {
  label: string;
  arcCost: number;
  children: string[];
}

interface AONode {
  nodeId: string;
  label: string;
  nodeType: 'OR' | 'AND' | 'LEAF';
  heuristic: number;
  cost: number;
  solved: boolean;
  expanded: boolean;
  hyperarcs: AOHyperarc[];
  bestArcIdx: number | null;
  parents: Set<string>;
  action?: 'LOCATE' | 'COLLECT' | 'DELIVER' | 'NAVIGATE_END';
  product?: string;
  targetPos?: Coord;
}

export interface AOStarSummary {
  found: boolean;
  totalEstimatedCost: number;
  selectedPlanLabel: string;
  steps: TaskStep[];
  alternativePlans: Array<{ label: string; cost: number; isBest: boolean }>;
  nodesExpanded: number;
  executionTimeMs: number;
  solutionTreeLines: string[];
}

function permutations<T>(arr: T[]): T[][] {
  if (arr.length <= 1) return [arr];
  const out: T[][] = [];
  for (let i = 0; i < arr.length; i++) {
    const rest = [...arr.slice(0, i), ...arr.slice(i + 1)];
    for (const p of permutations(rest)) {
      out.push([arr[i], ...p]);
    }
  }
  return out;
}

export class AOStarPlanner {
  private readonly LOCATE_COST = 1;
  private readonly PACKING_COST = 1;
  private nodes = new Map<string, AONode>();
  private costCache = new Map<string, number>();
  private idCounter = 0;

  constructor(
    private warehouse: Warehouse,
    private pathCostFn?: (src: Coord, dst: Coord) => number
  ) {}

  private nextId(prefix: string): string {
    this.idCounter += 1;
    return `${prefix}_${this.idCounter}`;
  }

  private travelCost(src: Coord, dst: Coord): number {
    const key = `${src[0]},${src[1]}->${dst[0]},${dst[1]}`;
    const cached = this.costCache.get(key);
    if (cached !== undefined) return cached;

    let cost: number;
    if (sameCoord(src, dst)) {
      cost = 0;
    } else if (this.pathCostFn) {
      cost = this.pathCostFn(src, dst);
    } else {
      const res = astarSearch(this.warehouse, src, dst);
      cost = res.found ? res.totalCost : Infinity;
    }
    this.costCache.set(key, cost);
    return cost;
  }

  private admissibleRemainingH(
    currentPos: Coord,
    remaining: string[],
    packingPos: Coord,
    finalDestination?: Coord
  ): number {
    const endPos = finalDestination ?? packingPos;
    const packToEnd = !sameCoord(endPos, packingPos) ? manhattanDistance(packingPos, endPos) : 0;

    if (remaining.length === 0) {
      return manhattanDistance(currentPos, packingPos) + this.PACKING_COST + packToEnd;
    }
    let bestLb = 0;
    for (const item of remaining) {
      const shelves = this.warehouse.getShelvesForProduct(item);
      if (shelves.length === 0) return Infinity;
      const minToShelf = Math.min(...shelves.map((s) => manhattanDistance(currentPos, s)));
      const minShelfToPack = Math.min(...shelves.map((s) => manhattanDistance(s, packingPos)));
      bestLb = Math.max(
        bestLb,
        minToShelf +
          minShelfToPack +
          this.LOCATE_COST * remaining.length +
          this.PACKING_COST +
          packToEnd
      );
    }
    return bestLb;
  }

  private addNode(node: AONode): AONode {
    this.nodes.set(node.nodeId, node);
    return node;
  }

  private linkHyperarc(parentId: string, label: string, arcCost: number, childIds: string[]): void {
    const parent = this.nodes.get(parentId)!;
    parent.hyperarcs.push({ label, arcCost, children: childIds });
    for (const cid of childIds) {
      this.nodes.get(cid)!.parents.add(parentId);
    }
  }

  private expandNode(
    nodeId: string,
    startPos: Coord,
    order: string[],
    metaMap: Map<string, { kind: string; pos: Coord; items?: string[]; seq?: string[] }>,
    finalDestination?: Coord
  ): void {
    const node = this.nodes.get(nodeId)!;
    if (node.expanded) return;
    node.expanded = true;

    const packing = this.warehouse.packingStation;
    const endPos = finalDestination ?? packing;
    const endNote = !sameCoord(endPos, packing) ? ` -> End (${endPos[0]}, ${endPos[1]})` : '';
    const meta = metaMap.get(nodeId);

    if (nodeId === 'ROOT') {
      const batchId = this.nextId('STRAT_BATCH');
      const batchH = this.admissibleRemainingH(startPos, order, packing, endPos);
      this.addNode({
        nodeId: batchId,
        label: `Strategy A: Batch Collect All -> Packing${endNote}`,
        nodeType: 'OR',
        heuristic: batchH,
        cost: batchH,
        solved: false,
        expanded: false,
        hyperarcs: [],
        bestArcIdx: null,
        parents: new Set(),
      });
      metaMap.set(batchId, { kind: 'BATCH_SEQUENCES', pos: startPos, items: [...order] });
      this.linkHyperarc('ROOT', 'Batch Collect & Deliver', 0, [batchId]);

      if (order.length >= 2) {
        const splitId = this.nextId('STRAT_SPLIT');
        const splitH = batchH + manhattanDistance(startPos, packing);
        this.addNode({
          nodeId: splitId,
          label: `Strategy B: Individual Item Trips -> Packing${endNote}`,
          nodeType: 'AND',
          heuristic: splitH,
          cost: splitH,
          solved: false,
          expanded: false,
          hyperarcs: [],
          bestArcIdx: null,
          parents: new Set(),
        });
        metaMap.set(splitId, { kind: 'SPLIT_TRIPS', pos: startPos, items: [...order] });
        this.linkHyperarc('ROOT', 'Split Item Deliveries', 0, [splitId]);
      }
      return;
    }

    if (!meta) return;

    if (meta.kind === 'BATCH_SEQUENCES') {
      const items = meta.items ?? [];
      let sequences: string[][];
      if (items.length <= 4) {
        sequences = permutations(items);
      } else {
        sequences = [[...items], [...items].reverse()];
      }

      for (const seq of sequences) {
        const seqId = this.nextId('SEQ');
        const seqH = this.admissibleRemainingH(meta.pos, seq, packing, endPos);
        this.addNode({
          nodeId: seqId,
          label: `Batch Sequence: ${seq.join(' -> ')} -> Packing${endNote}`,
          nodeType: 'OR',
          heuristic: seqH,
          cost: seqH,
          solved: false,
          expanded: false,
          hyperarcs: [],
          bestArcIdx: null,
          parents: new Set(),
        });
        metaMap.set(seqId, { kind: 'BATCH_SHELF_CHAIN', pos: meta.pos, seq: [...seq] });
        this.linkHyperarc(nodeId, `Order (${seq.join(' -> ')})`, 0, [seqId]);
      }
      return;
    }

    if (meta.kind === 'BATCH_SHELF_CHAIN') {
      const seq = meta.seq ?? [];
      const item = seq[0];
      const rest = seq.slice(1);
      const shelves = this.warehouse.getShelvesForProduct(item);

      for (const shelfPos of shelves) {
        const stepAndId = this.nextId('STEP_AND');
        const travel = this.travelCost(meta.pos, shelfPos);
        const remH = this.admissibleRemainingH(shelfPos, rest, packing, endPos);
        const stepH = this.LOCATE_COST + travel + remH;

        const stepNode = this.addNode({
          nodeId: stepAndId,
          label: `Handle ${item} @ (${shelfPos[0]}, ${shelfPos[1]})`,
          nodeType: 'AND',
          heuristic: stepH,
          cost: stepH,
          solved: false,
          expanded: true,
          hyperarcs: [],
          bestArcIdx: 0,
          parents: new Set(),
        });

        const locId = this.nextId('LOC');
        this.addNode({
          nodeId: locId,
          label: `Locate ${item} at shelf (${shelfPos[0]}, ${shelfPos[1]})`,
          nodeType: 'LEAF',
          heuristic: this.LOCATE_COST,
          cost: this.LOCATE_COST,
          solved: true,
          expanded: true,
          hyperarcs: [],
          bestArcIdx: null,
          parents: new Set(),
          action: 'LOCATE',
          product: item,
          targetPos: shelfPos,
        });

        const colId = this.nextId('COL');
        this.addNode({
          nodeId: colId,
          label: `Collect ${item} at (${shelfPos[0]}, ${shelfPos[1]}) (est. cost ${travel.toFixed(0)})`,
          nodeType: 'LEAF',
          heuristic: travel,
          cost: travel,
          solved: true,
          expanded: true,
          hyperarcs: [],
          bestArcIdx: null,
          parents: new Set(),
          action: 'COLLECT',
          product: item,
          targetPos: shelfPos,
        });

        const children = [locId, colId];

        if (rest.length > 0) {
          const nextChainId = this.nextId('CHAIN');
          this.addNode({
            nodeId: nextChainId,
            label: `Continue: ${rest.join(' -> ')}`,
            nodeType: 'OR',
            heuristic: remH,
            cost: remH,
            solved: false,
            expanded: false,
            hyperarcs: [],
            bestArcIdx: null,
            parents: new Set(),
          });
          metaMap.set(nextChainId, { kind: 'BATCH_SHELF_CHAIN', pos: shelfPos, seq: rest });
          children.push(nextChainId);
        } else {
          const delId = this.nextId('DELIV');
          const delTravel = this.travelCost(shelfPos, packing) + this.PACKING_COST;
          this.addNode({
            nodeId: delId,
            label: `Deliver order to Packing Station (${packing[0]}, ${packing[1]}) (est. cost ${delTravel.toFixed(0)})`,
            nodeType: 'LEAF',
            heuristic: delTravel,
            cost: delTravel,
            solved: true,
            expanded: true,
            hyperarcs: [],
            bestArcIdx: null,
            parents: new Set(),
            action: 'DELIVER',
            targetPos: packing,
          });
          children.push(delId);

          if (!sameCoord(endPos, packing)) {
            const endId = this.nextId('ENDPT');
            const endTravel = this.travelCost(packing, endPos);
            this.addNode({
              nodeId: endId,
              label: `Move to Ending Point (${endPos[0]}, ${endPos[1]}) (est. cost ${endTravel.toFixed(0)})`,
              nodeType: 'LEAF',
              heuristic: endTravel,
              cost: endTravel,
              solved: true,
              expanded: true,
              hyperarcs: [],
              bestArcIdx: null,
              parents: new Set(),
              action: 'NAVIGATE_END',
              targetPos: endPos,
            });
            children.push(endId);
          }
        }

        this.linkHyperarc(stepAndId, `AND: Locate+Collect ${item}`, 0, children);
        stepNode.bestArcIdx = 0;
        this.linkHyperarc(nodeId, `Use shelf (${shelfPos[0]}, ${shelfPos[1]}) for ${item}`, 0, [stepAndId]);
      }
      return;
    }

    if (meta.kind === 'SPLIT_TRIPS') {
      const items = meta.items ?? [];
      const tripChildren: string[] = [];
      let curPos = meta.pos;

      for (const item of items) {
        const shelves = this.warehouse.getShelvesForProduct(item);
        const shelfPos = shelves.reduce((best, s) =>
          this.travelCost(curPos, s) < this.travelCost(curPos, best) ? s : best
        );
        const travelToShelf = this.travelCost(curPos, shelfPos);
        const travelToPack = this.travelCost(shelfPos, packing) + this.PACKING_COST;

        const locId = this.nextId('LOC_S');
        this.addNode({
          nodeId: locId,
          label: `Locate ${item} at (${shelfPos[0]}, ${shelfPos[1]})`,
          nodeType: 'LEAF',
          heuristic: this.LOCATE_COST,
          cost: this.LOCATE_COST,
          solved: true,
          expanded: true,
          hyperarcs: [],
          bestArcIdx: null,
          parents: new Set(),
          action: 'LOCATE',
          product: item,
          targetPos: shelfPos,
        });

        const colId = this.nextId('COL_S');
        this.addNode({
          nodeId: colId,
          label: `Collect ${item} at (${shelfPos[0]}, ${shelfPos[1]})`,
          nodeType: 'LEAF',
          heuristic: travelToShelf,
          cost: travelToShelf,
          solved: true,
          expanded: true,
          hyperarcs: [],
          bestArcIdx: null,
          parents: new Set(),
          action: 'COLLECT',
          product: item,
          targetPos: shelfPos,
        });

        const delId = this.nextId('DEL_S');
        this.addNode({
          nodeId: delId,
          label: `Deliver ${item} to Packing (${packing[0]}, ${packing[1]})`,
          nodeType: 'LEAF',
          heuristic: travelToPack,
          cost: travelToPack,
          solved: true,
          expanded: true,
          hyperarcs: [],
          bestArcIdx: null,
          parents: new Set(),
          action: 'DELIVER',
          targetPos: packing,
        });

        tripChildren.push(locId, colId, delId);
        curPos = packing;
      }

      if (!sameCoord(endPos, packing)) {
        const endId = this.nextId('END_S');
        const endTravel = this.travelCost(packing, endPos);
        this.addNode({
          nodeId: endId,
          label: `Move to Ending Point (${endPos[0]}, ${endPos[1]}) (est. cost ${endTravel.toFixed(0)})`,
          nodeType: 'LEAF',
          heuristic: endTravel,
          cost: endTravel,
          solved: true,
          expanded: true,
          hyperarcs: [],
          bestArcIdx: null,
          parents: new Set(),
          action: 'NAVIGATE_END',
          targetPos: endPos,
        });
        tripChildren.push(endId);
      }

      this.linkHyperarc(nodeId, 'AND: Split Trips', 0, tripChildren);
      node.bestArcIdx = 0;
    }
  }

  private collectUnexpandedInBestGraph(rootId: string): string[] {
    const unexpanded: string[] = [];
    const visited = new Set<string>();
    const stack = [rootId];

    while (stack.length > 0) {
      const nid = stack.pop()!;
      if (visited.has(nid)) continue;
      visited.add(nid);
      const node = this.nodes.get(nid)!;
      if (node.solved) continue;
      if (!node.expanded) {
        unexpanded.push(nid);
        continue;
      }
      if (node.bestArcIdx !== null && node.hyperarcs[node.bestArcIdx]) {
        const arc = node.hyperarcs[node.bestArcIdx];
        for (let i = arc.children.length - 1; i >= 0; i--) {
          stack.push(arc.children[i]);
        }
      }
    }
    return unexpanded;
  }

  private reviseAncestors(startIds: string[]): void {
    const queue = [...startIds];
    const inQueue = new Set(startIds);

    while (queue.length > 0) {
      const nid = queue.shift()!;
      inQueue.delete(nid);
      const node = this.nodes.get(nid)!;
      if (node.hyperarcs.length === 0) continue;

      const oldCost = node.cost;
      const oldSolved = node.solved;
      const oldBest = node.bestArcIdx;

      if (node.nodeType === 'OR') {
        let bestIdx = 0;
        let bestCost = Infinity;
        node.hyperarcs.forEach((arc, idx) => {
          const arcTotal =
            arc.arcCost + arc.children.reduce((acc, c) => acc + this.nodes.get(c)!.cost, 0);
          if (arcTotal < bestCost) {
            bestCost = arcTotal;
            bestIdx = idx;
          }
        });
        node.bestArcIdx = bestIdx;
        node.cost = bestCost;
        node.solved = node.hyperarcs[bestIdx].children.every((c) => this.nodes.get(c)!.solved);
      } else if (node.nodeType === 'AND') {
        const arc = node.hyperarcs[0];
        node.bestArcIdx = 0;
        node.cost = arc.arcCost + arc.children.reduce((acc, c) => acc + this.nodes.get(c)!.cost, 0);
        node.solved = arc.children.every((c) => this.nodes.get(c)!.solved);
      }

      if (node.cost !== oldCost || node.solved !== oldSolved || node.bestArcIdx !== oldBest) {
        for (const pid of node.parents) {
          if (!inQueue.has(pid)) {
            queue.push(pid);
            inQueue.add(pid);
          }
        }
      }
    }
  }

  solve(startPos: Coord, order: string[], finalDestination?: Coord): AOStarSummary {
    const t0 = performance.now();
    const cleanOrder = order.filter((item, idx) => item in PRODUCT_SHELVES && order.indexOf(item) === idx);
    const packing = this.warehouse.packingStation;
    const endPos = finalDestination ?? packing;

    if (cleanOrder.length === 0) {
      if (finalDestination) {
        const directCost = this.travelCost(startPos, finalDestination);
        const elapsed = performance.now() - t0;
        if (!Number.isFinite(directCost)) {
          return {
            found: false,
            totalEstimatedCost: Infinity,
            selectedPlanLabel: `Direct Route Unreachable: (${startPos[0]}, ${startPos[1]}) -> (${finalDestination[0]}, ${finalDestination[1]})`,
            steps: [],
            alternativePlans: [],
            nodesExpanded: 1,
            executionTimeMs: elapsed,
            solutionTreeLines: [
              `Ending Point (${finalDestination[0]}, ${finalDestination[1]}) is unreachable from (${startPos[0]}, ${startPos[1]}).`,
            ],
          };
        }
        const label = `Direct Navigation: (${startPos[0]}, ${startPos[1]}) -> Ending Point (${finalDestination[0]}, ${finalDestination[1]})`;
        return {
          found: true,
          totalEstimatedCost: directCost,
          selectedPlanLabel: label,
          steps: [
            {
              action: 'NAVIGATE_END',
              targetPos: [...finalDestination],
              description: `Move directly to Ending Point (${finalDestination[0]}, ${finalDestination[1]})`,
              estimatedCost: directCost,
            },
          ],
          alternativePlans: [{ label, cost: directCost, isBest: true }],
          nodesExpanded: 1,
          executionTimeMs: elapsed,
          solutionTreeLines: [
            `- (OR) ${label} | cost=${directCost.toFixed(1)} [SOLVED]`,
            `  - (LEAF) Move directly to Ending Point (${finalDestination[0]}, ${finalDestination[1]}) | cost=${directCost.toFixed(1)} [SOLVED]`,
          ],
        };
      }

      return {
        found: false,
        totalEstimatedCost: 0,
        selectedPlanLabel: 'Empty Order',
        steps: [],
        alternativePlans: [],
        nodesExpanded: 0,
        executionTimeMs: performance.now() - t0,
        solutionTreeLines: ['No valid products in order.'],
      };
    }

    this.nodes.clear();
    this.costCache.clear();
    this.idCounter = 0;

    const rootH = this.admissibleRemainingH(startPos, cleanOrder, packing, endPos);
    const endSuffix = !sameCoord(endPos, packing) ? ` -> End (${endPos[0]}, ${endPos[1]})` : '';
    this.addNode({
      nodeId: 'ROOT',
      label: `Fulfill Order: ${cleanOrder.join(', ')}${endSuffix}`,
      nodeType: 'OR',
      heuristic: rootH,
      cost: rootH,
      solved: false,
      expanded: false,
      hyperarcs: [],
      bestArcIdx: null,
      parents: new Set(),
    });

    const metaMap = new Map<string, { kind: string; pos: Coord; items?: string[]; seq?: string[] }>();
    let nodesExpanded = 0;
    let iterations = 0;

    while (!this.nodes.get('ROOT')!.solved && iterations < 5000) {
      iterations++;
      const frontier = this.collectUnexpandedInBestGraph('ROOT');
      if (frontier.length === 0) break;
      const targetId = frontier[0];
      this.expandNode(targetId, startPos, cleanOrder, metaMap, endPos);
      nodesExpanded++;

      const toRevise = [targetId];
      for (const arc of this.nodes.get(targetId)!.hyperarcs) {
        for (const cid of arc.children) {
          const child = this.nodes.get(cid)!;
          if (child.hyperarcs.length > 0 || child.solved) toRevise.push(cid);
        }
      }
      this.reviseAncestors(toRevise);
    }

    const rootNode = this.nodes.get('ROOT')!;
    if (!rootNode.solved || !Number.isFinite(rootNode.cost)) {
      return {
        found: false,
        totalEstimatedCost: Infinity,
        selectedPlanLabel: 'Unreachable Order',
        steps: [],
        alternativePlans: [],
        nodesExpanded,
        executionTimeMs: performance.now() - t0,
        solutionTreeLines: ['Could not find a valid task plan (unreachable shelf or packing station).'],
      };
    }

    const steps: TaskStep[] = [];
    const treeLines: string[] = [];
    const walk = (nid: string, depth: number) => {
      const node = this.nodes.get(nid)!;
      const indent = '  '.repeat(depth);
      const marker = node.solved ? '[SOLVED]' : '[OPEN]';
      treeLines.push(`${indent}- (${node.nodeType}) ${node.label} | cost=${node.cost.toFixed(1)} ${marker}`);
      if (node.nodeType === 'LEAF' && node.action && node.targetPos) {
        steps.push({
          action: node.action,
          product: node.product,
          targetPos: node.targetPos,
          description: node.label,
          estimatedCost: node.cost,
        });
        return;
      }
      if (node.bestArcIdx !== null && node.hyperarcs[node.bestArcIdx]) {
        for (const cid of node.hyperarcs[node.bestArcIdx].children) {
          walk(cid, depth + 1);
        }
      }
    };
    walk('ROOT', 0);

    const alternatives: Array<{ label: string; cost: number; isBest: boolean }> = [];
    rootNode.hyperarcs.forEach((arc, idx) => {
      const child = this.nodes.get(arc.children[0])!;
      const isBest = idx === rootNode.bestArcIdx;
      alternatives.push({ label: child.label, cost: child.cost, isBest });
      if (child.nodeType === 'OR' && child.expanded) {
        child.hyperarcs.forEach((seqArc, seqIdx) => {
          const seqChild = this.nodes.get(seqArc.children[0])!;
          alternatives.push({
            label: `  ${seqChild.label}`,
            cost: seqChild.cost,
            isBest: isBest && seqIdx === child.bestArcIdx,
          });
        });
      }
    });

    const selectedLabel =
      rootNode.bestArcIdx !== null
        ? this.nodes.get(rootNode.hyperarcs[rootNode.bestArcIdx].children[0])!.label
        : 'Unknown';

    return {
      found: true,
      totalEstimatedCost: rootNode.cost,
      selectedPlanLabel: selectedLabel,
      steps,
      alternativePlans: alternatives,
      nodesExpanded,
      executionTimeMs: performance.now() - t0,
      solutionTreeLines: treeLines,
    };
  }
}
