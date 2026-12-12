"""
algorithms/aostar.py
Genuine AO* (AND-OR Graph Search) implementation for Intelligent Warehouse Task Planning.
"""

from collections import deque
from dataclasses import dataclass, field
import itertools
import time
from typing import Callable, Dict, List, Optional, Set, Tuple

from algorithms import Coord, manhattan_distance


@dataclass
class AOHyperarc:
    """Directed hyperarc from a parent node to 1..k child nodes."""

    label: str
    arc_cost: float
    children: List[str] = field(default_factory=list)


@dataclass
class AONode:
    """Node in the warehouse AND-OR task-planning graph."""

    node_id: str
    label: str
    node_type: str  # "OR", "AND", or "LEAF"
    heuristic: float = 0.0
    cost: float = 0.0
    solved: bool = False
    expanded: bool = False
    hyperarcs: List[AOHyperarc] = field(default_factory=list)
    best_arc_idx: Optional[int] = None
    parents: Set[str] = field(default_factory=set)
    action: Optional[str] = None
    product: Optional[str] = None
    target_pos: Optional[Coord] = None


@dataclass
class AOStarResult:
    """Output of the AO* solver including the selected solution graph and alternatives."""

    found: bool
    total_cost: float
    selected_plan_label: str
    subtasks: List[Dict]
    alternative_plans: List[Tuple[str, float, bool]]
    nodes_expanded: int
    execution_time_ms: float
    solution_tree_lines: List[str]


class AOStarPlanner:
    """AND-OR Graph Search (AO*) planner for multi-item warehouse orders."""

    LOCATE_ACTION_COST = 1.0
    PACKING_DROP_COST = 1.0

    def __init__(
        self,
        warehouse,
        path_cost_fn: Optional[Callable[[Coord, Coord], float]] = None,
    ) -> None:
        self.warehouse = warehouse
        self.path_cost_fn = path_cost_fn
        self.nodes: Dict[str, AONode] = {}
        self._cost_cache: Dict[Tuple[Coord, Coord], float] = {}
        self._id_counter = 0

    def _next_id(self, prefix: str) -> str:
        self._id_counter += 1
        return f"{prefix}_{self._id_counter}"

    def _travel_cost(self, src: Coord, dst: Coord) -> float:
        key = (src, dst)
        if key in self._cost_cache:
            return self._cost_cache[key]

        if src == dst:
            cost = 0.0
        elif self.path_cost_fn is not None:
            cost = float(self.path_cost_fn(src, dst))
        else:
            from algorithms.astar import astar_search

            res = astar_search(self.warehouse, src, dst)
            cost = float(res.total_cost) if res.found else float("inf")

        self._cost_cache[key] = cost
        return cost

    def _admissible_remaining_h(
        self,
        current_pos: Coord,
        remaining_items: Tuple[str, ...],
        packing_pos: Coord,
        final_destination: Optional[Coord] = None,
    ) -> float:
        end_pos = final_destination if final_destination is not None else packing_pos
        pack_to_end = (
            float(manhattan_distance(packing_pos, end_pos))
            if end_pos != packing_pos
            else 0.0
        )

        if not remaining_items:
            return (
                float(manhattan_distance(current_pos, packing_pos))
                + self.PACKING_DROP_COST
                + pack_to_end
            )

        best_lb = 0.0
        for item in remaining_items:
            shelves = self.warehouse.get_shelves_for_product(item)
            if not shelves:
                return float("inf")
            min_to_shelf = min(manhattan_distance(current_pos, s) for s in shelves)
            min_shelf_to_pack = min(manhattan_distance(s, packing_pos) for s in shelves)
            best_lb = max(
                best_lb,
                float(min_to_shelf + min_shelf_to_pack)
                + self.LOCATE_ACTION_COST * len(remaining_items)
                + self.PACKING_DROP_COST
                + pack_to_end,
            )
        return best_lb

    def _add_node(self, node: AONode) -> AONode:
        self.nodes[node.node_id] = node
        return node

    def _link_hyperarc(self, parent_id: str, label: str, arc_cost: float, child_ids: List[str]) -> None:
        parent = self.nodes[parent_id]
        parent.hyperarcs.append(AOHyperarc(label=label, arc_cost=arc_cost, children=child_ids))
        for cid in child_ids:
            self.nodes[cid].parents.add(parent_id)

    def _build_initial_and_or_graph(
        self,
        start_pos: Coord,
        order: List[str],
        final_destination: Optional[Coord] = None,
    ) -> str:
        self.nodes.clear()
        self._cost_cache.clear()
        self._id_counter = 0

        packing = self.warehouse.packing_station
        end_pos = final_destination if final_destination is not None else packing
        order_tuple = tuple(order)
        root_h = self._admissible_remaining_h(start_pos, order_tuple, packing, end_pos)

        end_suffix = f" -> End {end_pos}" if end_pos != packing else ""
        root = self._add_node(
            AONode(
                node_id="ROOT",
                label=f"Fulfill Order: {', '.join(order)}{end_suffix}",
                node_type="OR",
                heuristic=root_h,
                cost=root_h,
            )
        )
        return root.node_id

    def _expand_node(
        self,
        node_id: str,
        start_pos: Coord,
        order: List[str],
        expansion_metadata: Dict[str, dict],
        final_destination: Optional[Coord] = None,
    ) -> None:
        node = self.nodes[node_id]
        if node.expanded:
            return
        node.expanded = True

        packing = self.warehouse.packing_station
        end_pos = final_destination if final_destination is not None else packing
        meta = expansion_metadata.get(node_id, {})

        if node_id == "ROOT":
            batch_id = self._next_id("STRAT_BATCH")
            batch_h = self._admissible_remaining_h(start_pos, tuple(order), packing, end_pos)
            end_note = f" -> End {end_pos}" if end_pos != packing else ""
            self._add_node(
                AONode(
                    node_id=batch_id,
                    label=f"Strategy A: Batch Collect All -> Packing{end_note}",
                    node_type="OR",
                    heuristic=batch_h,
                    cost=batch_h,
                )
            )
            expansion_metadata[batch_id] = {
                "kind": "BATCH_SEQUENCES",
                "pos": start_pos,
                "items": list(order),
            }
            self._link_hyperarc("ROOT", "Batch Collect & Deliver", 0.0, [batch_id])

            if len(order) >= 2:
                split_id = self._next_id("STRAT_SPLIT")
                split_h = batch_h + float(manhattan_distance(start_pos, packing))
                self._add_node(
                    AONode(
                        node_id=split_id,
                        label=f"Strategy B: Individual Item Trips -> Packing{end_note}",
                        node_type="AND",
                        heuristic=split_h,
                        cost=split_h,
                    )
                )
                expansion_metadata[split_id] = {
                    "kind": "SPLIT_TRIPS",
                    "pos": start_pos,
                    "items": list(order),
                }
                self._link_hyperarc("ROOT", "Split Item Deliveries", 0.0, [split_id])
            return

        kind = meta.get("kind")

        if kind == "BATCH_SEQUENCES":
            pos: Coord = meta["pos"]
            items: List[str] = meta["items"]

            if len(items) <= 4:
                sequences = list(itertools.permutations(items))
            else:
                sequences = [tuple(items), tuple(reversed(items))]
                rem = list(items)
                cur = pos
                nearest_seq = []
                while rem:
                    nxt = min(
                        rem,
                        key=lambda it: min(
                            manhattan_distance(cur, s)
                            for s in self.warehouse.get_shelves_for_product(it)
                        ),
                    )
                    nearest_seq.append(nxt)
                    s_best = min(
                        self.warehouse.get_shelves_for_product(nxt),
                        key=lambda s: manhattan_distance(cur, s),
                    )
                    cur = s_best
                    rem.remove(nxt)
                if tuple(nearest_seq) not in sequences:
                    sequences.append(tuple(nearest_seq))

            end_note = f" -> End {end_pos}" if end_pos != packing else ""
            for seq in sequences:
                seq_node_id = self._next_id("SEQ")
                seq_h = self._admissible_remaining_h(pos, seq, packing, end_pos)
                self._add_node(
                    AONode(
                        node_id=seq_node_id,
                        label=f"Batch Sequence: {' -> '.join(seq)} -> Packing{end_note}",
                        node_type="OR",
                        heuristic=seq_h,
                        cost=seq_h,
                    )
                )
                expansion_metadata[seq_node_id] = {
                    "kind": "BATCH_SHELF_CHAIN",
                    "pos": pos,
                    "seq": list(seq),
                }
                self._link_hyperarc(node_id, f"Order ({' -> '.join(seq)})", 0.0, [seq_node_id])
            return

        if kind == "BATCH_SHELF_CHAIN":
            pos = meta["pos"]
            seq = meta["seq"]
            item = seq[0]
            rest = seq[1:]
            shelves = self.warehouse.get_shelves_for_product(item)

            for shelf_pos in shelves:
                step_and_id = self._next_id("STEP_AND")
                travel = self._travel_cost(pos, shelf_pos)
                rem_h = self._admissible_remaining_h(
                    shelf_pos, tuple(rest), packing, end_pos
                )
                step_h = self.LOCATE_ACTION_COST + travel + rem_h

                self._add_node(
                    AONode(
                        node_id=step_and_id,
                        label=f"Handle {item} @ {shelf_pos}",
                        node_type="AND",
                        heuristic=step_h,
                        cost=step_h,
                    )
                )

                loc_id = self._next_id("LOC")
                self._add_node(
                    AONode(
                        node_id=loc_id,
                        label=f"Locate {item} at shelf {shelf_pos}",
                        node_type="LEAF",
                        heuristic=self.LOCATE_ACTION_COST,
                        cost=self.LOCATE_ACTION_COST,
                        solved=True,
                        expanded=True,
                        action="LOCATE",
                        product=item,
                        target_pos=shelf_pos,
                    )
                )

                col_id = self._next_id("COL")
                self._add_node(
                    AONode(
                        node_id=col_id,
                        label=f"Collect {item} at {shelf_pos} (est. cost {travel:.0f})",
                        node_type="LEAF",
                        heuristic=travel,
                        cost=travel,
                        solved=True,
                        expanded=True,
                        action="COLLECT",
                        product=item,
                        target_pos=shelf_pos,
                    )
                )

                children = [loc_id, col_id]

                if rest:
                    next_chain_id = self._next_id("CHAIN")
                    self._add_node(
                        AONode(
                            node_id=next_chain_id,
                            label=f"Continue: {' -> '.join(rest)}",
                            node_type="OR",
                            heuristic=rem_h,
                            cost=rem_h,
                        )
                    )
                    expansion_metadata[next_chain_id] = {
                        "kind": "BATCH_SHELF_CHAIN",
                        "pos": shelf_pos,
                        "seq": rest,
                    }
                    children.append(next_chain_id)
                else:
                    del_id = self._next_id("DELIV")
                    del_travel = self._travel_cost(shelf_pos, packing) + self.PACKING_DROP_COST
                    self._add_node(
                        AONode(
                            node_id=del_id,
                            label=f"Deliver order to Packing Station {packing} (est. cost {del_travel:.0f})",
                            node_type="LEAF",
                            heuristic=del_travel,
                            cost=del_travel,
                            solved=True,
                            expanded=True,
                            action="DELIVER",
                            product=None,
                            target_pos=packing,
                        )
                    )
                    children.append(del_id)

                    if end_pos != packing:
                        end_id = self._next_id("ENDPT")
                        end_travel = self._travel_cost(packing, end_pos)
                        self._add_node(
                            AONode(
                                node_id=end_id,
                                label=f"Move to Ending Point {end_pos} (est. cost {end_travel:.0f})",
                                node_type="LEAF",
                                heuristic=end_travel,
                                cost=end_travel,
                                solved=True,
                                expanded=True,
                                action="NAVIGATE_END",
                                product=None,
                                target_pos=end_pos,
                            )
                        )
                        children.append(end_id)

                self._link_hyperarc(step_and_id, f"AND: Locate+Collect {item}@{shelf_pos}", 0.0, children)
                step_and_node = self.nodes[step_and_id]
                step_and_node.expanded = True
                step_and_node.best_arc_idx = 0

                self._link_hyperarc(
                    node_id, f"Use shelf {shelf_pos} for {item}", 0.0, [step_and_id]
                )
            return

        if kind == "SPLIT_TRIPS":
            pos = meta["pos"]
            items = meta["items"]
            trip_children: List[str] = []
            cur_pos = pos

            for item in items:
                shelves = self.warehouse.get_shelves_for_product(item)
                shelf_pos = min(shelves, key=lambda s: self._travel_cost(cur_pos, s))
                travel_to_shelf = self._travel_cost(cur_pos, shelf_pos)
                travel_to_pack = self._travel_cost(shelf_pos, packing) + self.PACKING_DROP_COST

                loc_id = self._next_id("LOC_S")
                self._add_node(
                    AONode(
                        node_id=loc_id,
                        label=f"Locate {item} at {shelf_pos}",
                        node_type="LEAF",
                        heuristic=self.LOCATE_ACTION_COST,
                        cost=self.LOCATE_ACTION_COST,
                        solved=True,
                        expanded=True,
                        action="LOCATE",
                        product=item,
                        target_pos=shelf_pos,
                    )
                )
                col_id = self._next_id("COL_S")
                self._add_node(
                    AONode(
                        node_id=col_id,
                        label=f"Collect {item} at {shelf_pos}",
                        node_type="LEAF",
                        heuristic=travel_to_shelf,
                        cost=travel_to_shelf,
                        solved=True,
                        expanded=True,
                        action="COLLECT",
                        product=item,
                        target_pos=shelf_pos,
                    )
                )
                del_id = self._next_id("DEL_S")
                self._add_node(
                    AONode(
                        node_id=del_id,
                        label=f"Deliver {item} to Packing {packing}",
                        node_type="LEAF",
                        heuristic=travel_to_pack,
                        cost=travel_to_pack,
                        solved=True,
                        expanded=True,
                        action="DELIVER",
                        product=item,
                        target_pos=packing,
                    )
                )
                trip_children.extend([loc_id, col_id, del_id])
                cur_pos = packing

            if end_pos != packing:
                end_id = self._next_id("END_S")
                end_travel = self._travel_cost(packing, end_pos)
                self._add_node(
                    AONode(
                        node_id=end_id,
                        label=f"Move to Ending Point {end_pos} (est. cost {end_travel:.0f})",
                        node_type="LEAF",
                        heuristic=end_travel,
                        cost=end_travel,
                        solved=True,
                        expanded=True,
                        action="NAVIGATE_END",
                        product=None,
                        target_pos=end_pos,
                    )
                )
                trip_children.append(end_id)

            self._link_hyperarc(node_id, "AND: Split Trips", 0.0, trip_children)
            node.best_arc_idx = 0

    def _collect_unexpanded_in_best_graph(self, root_id: str) -> List[str]:
        unexpanded: List[str] = []
        visited: Set[str] = set()
        stack = [root_id]

        while stack:
            nid = stack.pop()
            if nid in visited:
                continue
            visited.add(nid)
            node = self.nodes[nid]

            if node.solved:
                continue
            if not node.expanded:
                unexpanded.append(nid)
                continue

            if node.best_arc_idx is not None and node.hyperarcs:
                arc = node.hyperarcs[node.best_arc_idx]
                for child_id in reversed(arc.children):
                    stack.append(child_id)

        return unexpanded

    def _revise_ancestors(self, start_ids: List[str]) -> None:
        queue: deque = deque(start_ids)
        in_queue: Set[str] = set(start_ids)

        while queue:
            nid = queue.popleft()
            in_queue.discard(nid)
            node = self.nodes[nid]

            if not node.hyperarcs:
                continue

            old_cost = node.cost
            old_solved = node.solved
            old_best = node.best_arc_idx

            if node.node_type == "OR":
                best_idx = 0
                best_cost = float("inf")
                for idx, arc in enumerate(node.hyperarcs):
                    arc_total = arc.arc_cost + sum(self.nodes[c].cost for c in arc.children)
                    if arc_total < best_cost:
                        best_cost = arc_total
                        best_idx = idx
                node.best_arc_idx = best_idx
                node.cost = best_cost
                node.solved = all(
                    self.nodes[c].solved for c in node.hyperarcs[best_idx].children
                )
            elif node.node_type == "AND":
                arc = node.hyperarcs[0]
                node.best_arc_idx = 0
                node.cost = arc.arc_cost + sum(self.nodes[c].cost for c in arc.children)
                node.solved = all(self.nodes[c].solved for c in arc.children)

            if (
                node.cost != old_cost
                or node.solved != old_solved
                or node.best_arc_idx != old_best
            ):
                for pid in node.parents:
                    if pid not in in_queue:
                        queue.append(pid)
                        in_queue.add(pid)

    def _extract_solution_subtasks(self, root_id: str) -> Tuple[List[Dict], List[str]]:
        subtasks: List[Dict] = []
        tree_lines: List[str] = []

        def dfs(nid: str, depth: int) -> None:
            node = self.nodes[nid]
            indent = "  " * depth
            marker = "[SOLVED]" if node.solved else "[OPEN]"
            tree_lines.append(f"{indent}- ({node.node_type}) {node.label} | cost={node.cost:.1f} {marker}")

            if node.node_type == "LEAF" and node.action:
                subtasks.append(
                    {
                        "action": node.action,
                        "product": node.product,
                        "target_pos": node.target_pos,
                        "description": node.label,
                        "estimated_cost": node.cost,
                    }
                )
                return

            if node.best_arc_idx is not None and node.hyperarcs:
                arc = node.hyperarcs[node.best_arc_idx]
                for child_id in arc.children:
                    dfs(child_id, depth + 1)

        dfs(root_id, 0)
        return subtasks, tree_lines

    def solve(
        self,
        start_pos: Coord,
        order: List[str],
        final_destination: Optional[Coord] = None,
    ) -> AOStarResult:
        t0 = time.perf_counter()

        clean_order: List[str] = []
        for item in order:
            if item in self.warehouse.product_shelves and item not in clean_order:
                clean_order.append(item)

        if not clean_order:
            if final_destination is not None:
                direct_cost = self._travel_cost(start_pos, final_destination)
                elapsed = (time.perf_counter() - t0) * 1000.0
                if direct_cost == float("inf"):
                    return AOStarResult(
                        found=False,
                        total_cost=float("inf"),
                        selected_plan_label=f"Direct Route Unreachable: {start_pos} -> {final_destination}",
                        subtasks=[],
                        alternative_plans=[],
                        nodes_expanded=1,
                        execution_time_ms=elapsed,
                        solution_tree_lines=[
                            f"Ending Point {final_destination} is unreachable from {start_pos}."
                        ],
                    )
                label = f"Direct Navigation: {start_pos} -> Ending Point {final_destination}"
                subtask = {
                    "action": "NAVIGATE_END",
                    "product": None,
                    "target_pos": final_destination,
                    "description": f"Move directly to Ending Point {final_destination}",
                    "estimated_cost": direct_cost,
                }
                return AOStarResult(
                    found=True,
                    total_cost=direct_cost,
                    selected_plan_label=label,
                    subtasks=[subtask],
                    alternative_plans=[(label, direct_cost, True)],
                    nodes_expanded=1,
                    execution_time_ms=elapsed,
                    solution_tree_lines=[
                        f"- (OR) {label} | cost={direct_cost:.1f} [SOLVED]",
                        f"  - (LEAF) Move directly to Ending Point {final_destination} | cost={direct_cost:.1f} [SOLVED]",
                    ],
                )

            elapsed = (time.perf_counter() - t0) * 1000.0
            return AOStarResult(
                found=False,
                total_cost=0.0,
                selected_plan_label="Empty Order",
                subtasks=[],
                alternative_plans=[],
                nodes_expanded=0,
                execution_time_ms=elapsed,
                solution_tree_lines=["No valid products in order."],
            )

        root_id = self._build_initial_and_or_graph(
            start_pos, clean_order, final_destination=final_destination
        )
        expansion_metadata: Dict[str, dict] = {}
        nodes_expanded = 0
        max_iterations = 5000
        iterations = 0

        while not self.nodes[root_id].solved and iterations < max_iterations:
            iterations += 1
            frontier = self._collect_unexpanded_in_best_graph(root_id)
            if not frontier:
                break

            target_id = frontier[0]
            self._expand_node(
                target_id,
                start_pos,
                clean_order,
                expansion_metadata,
                final_destination=final_destination,
            )
            nodes_expanded += 1

            to_revise = [target_id]
            for arc in self.nodes[target_id].hyperarcs:
                for cid in arc.children:
                    if self.nodes[cid].hyperarcs or self.nodes[cid].solved:
                        to_revise.append(cid)
            self._revise_ancestors(to_revise)

        root_node = self.nodes[root_id]
        if not root_node.solved or root_node.cost == float("inf"):
            elapsed = (time.perf_counter() - t0) * 1000.0
            return AOStarResult(
                found=False,
                total_cost=float("inf"),
                selected_plan_label="Unreachable Order",
                subtasks=[],
                alternative_plans=[],
                nodes_expanded=nodes_expanded,
                execution_time_ms=elapsed,
                solution_tree_lines=["Could not find a valid task plan (unreachable shelf or packing station)."],
            )

        subtasks, tree_lines = self._extract_solution_subtasks(root_id)

        alternatives: List[Tuple[str, float, bool]] = []
        for idx, arc in enumerate(root_node.hyperarcs):
            child = self.nodes[arc.children[0]]
            is_best = idx == root_node.best_arc_idx
            alternatives.append((child.label, child.cost, is_best))
            if child.node_type == "OR" and child.expanded:
                for seq_idx, seq_arc in enumerate(child.hyperarcs):
                    seq_child = self.nodes[seq_arc.children[0]]
                    seq_best = is_best and (seq_idx == child.best_arc_idx)
                    alternatives.append((f"  {seq_child.label}", seq_child.cost, seq_best))

        best_arc = root_node.hyperarcs[root_node.best_arc_idx]
        selected_label = self.nodes[best_arc.children[0]].label
        elapsed = (time.perf_counter() - t0) * 1000.0

        return AOStarResult(
            found=True,
            total_cost=root_node.cost,
            selected_plan_label=selected_label,
            subtasks=subtasks,
            alternative_plans=alternatives,
            nodes_expanded=nodes_expanded,
            execution_time_ms=elapsed,
            solution_tree_lines=tree_lines,
        )
