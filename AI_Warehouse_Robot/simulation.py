"""
simulation.py
Core SimulationEngine coordinating:
- AO* Task Planning for customer orders
- Pathfinding execution (BFS, UCS, A*, Greedy)
- User-configurable starting and ending points
- Animated robot movement
- Battery safety estimation, automatic charging interruption, and task resumption
- Dynamic obstacle detection and route recalculation
- Side-by-side algorithm comparison
"""

from collections import deque
from typing import Deque, List, Optional, Tuple

from algorithms import SearchResult
from algorithms.astar import astar_search
from algorithms.bfs import bfs_search
from algorithms.greedy import greedy_search
from algorithms.ucs import ucs_search
from config import PATHFINDING_ALGORITHMS
from obstacle_manager import ObstacleManager
from performance import ComparisonRunner, PerformanceTracker
from robot import Robot, grid_to_pixel_center
from task_planner import TaskPlanSummary, TaskPlanner, TaskStep
from warehouse import Warehouse

Coord = Tuple[int, int]


class SimulationEngine:
    """Integrates warehouse, AI planners, battery, dynamic obstacles, and robot execution."""

    def __init__(self, warehouse: Optional[Warehouse] = None) -> None:
        self.warehouse: Warehouse = warehouse if warehouse is not None else Warehouse()
        self.robot: Robot = Robot(self.warehouse.start_pos)
        self.task_planner: TaskPlanner = TaskPlanner(self.warehouse)
        self.obstacle_manager: ObstacleManager = ObstacleManager(self.warehouse)
        self.performance: PerformanceTracker = PerformanceTracker()
        self.comparison_runner: ComparisonRunner = ComparisonRunner()

        self.selected_algorithm: str = "A*"
        self.selected_order: List[str] = ["Laptop", "Book"]
        self.task_queue: Deque[TaskStep] = deque()
        self.active_task: Optional[TaskStep] = None

        self.start_point: Coord = self.warehouse.start_pos
        self.end_point: Coord = self.warehouse.packing_station
        self.grid_click_mode: str = "NONE"

        self.paused: bool = False
        self.interrupted_for_charging: bool = False
        self.locate_timer: float = 0.0

        self.status_message: str = "Ready. Select products and click 'Start Order'."
        self.event_log: List[str] = ["Simulation initialized. Default order: Laptop, Book."]
        self.comparison_results: List[SearchResult] = []
        self.comparison_pair: Tuple[Coord, Coord] = (self.start_point, self.end_point)

        self.refresh_ao_star_preview()

    @property
    def obstacle_placement_mode(self) -> bool:
        return self.grid_click_mode == "OBSTACLE"

    @obstacle_placement_mode.setter
    def obstacle_placement_mode(self, value: bool) -> None:
        if value:
            self.grid_click_mode = "OBSTACLE"
        elif self.grid_click_mode == "OBSTACLE":
            self.grid_click_mode = "NONE"

    def set_grid_click_mode(self, mode: str) -> None:
        if self.grid_click_mode == mode:
            self.grid_click_mode = "NONE"
            self.log("Grid selection mode disabled.")
        else:
            self.grid_click_mode = mode
            if mode == "SET_START":
                self.log("Click an available grid cell to set the Starting Point.")
            elif mode == "SET_END":
                self.log("Click an available grid cell to set the Ending Point.")
            elif mode == "OBSTACLE":
                self.log("Dynamic obstacle placement mode: ON (click any open cell).")

    def log(self, message: str) -> None:
        self.status_message = message
        self.event_log.append(message)
        if len(self.event_log) > 30:
            self.event_log.pop(0)

    def set_algorithm(self, algorithm_name: str) -> None:
        if algorithm_name in PATHFINDING_ALGORITHMS:
            self.selected_algorithm = algorithm_name
            self.performance.active_algorithm = algorithm_name
            self.log(f"Pathfinding algorithm switched to {algorithm_name}.")
            self.refresh_ao_star_preview()

            if (
                self.robot.state == "MOVING"
                and self.robot.destination is not None
                and not self.paused
            ):
                self.recalculate_active_route(reason=f"Algorithm changed to {algorithm_name}")
            elif (
                self.robot.state in ("IDLE", "COMPLETED", "ERROR")
                and self.robot.destination == self.end_point
            ):
                self.update_custom_route_preview()

    def run_pathfinder(
        self, start: Coord, goal: Coord, algo_override: Optional[str] = None
    ) -> SearchResult:
        algo = algo_override or self.selected_algorithm
        if algo == "BFS":
            return bfs_search(self.warehouse, start, goal)
        if algo == "UCS":
            return ucs_search(self.warehouse, start, goal)
        if algo == "Greedy":
            return greedy_search(self.warehouse, start, goal)
        return astar_search(self.warehouse, start, goal)

    def update_custom_route_preview(self) -> SearchResult:
        res = self.run_pathfinder(self.start_point, self.end_point)
        self.performance.record_search(res)

        if res.found:
            self.robot.assign_route(res.path, res.explored, self.end_point)
            self.robot.state = "IDLE"
            self.robot.current_task = (
                f"Route ({self.selected_algorithm}): {self.start_point} -> {self.end_point}"
            )
            self.log(
                f"{self.selected_algorithm} route updated: {self.start_point} -> {self.end_point} "
                f"({res.path_length} steps, cost={res.total_cost:.0f})."
            )
        else:
            self.robot.clear_route()
            self.robot.destination = self.end_point
            self.robot.state = "ERROR"
            self.robot.current_task = f"No valid path: {self.start_point} -> {self.end_point}"
            self.log(f"No valid path exists from {self.start_point} to {self.end_point}!")

        return res

    def set_start_point(self, pos: Coord) -> Tuple[bool, str]:
        ok, msg = self.warehouse.is_valid_endpoint(pos)
        if not ok:
            self.log(msg)
            return False, msg

        self.start_point = pos
        self.task_queue.clear()
        self.active_task = None
        self.paused = False
        self.interrupted_for_charging = False

        self.robot.start_pos = pos
        self.robot.grid_pos = pos
        self.robot.pixel_pos = grid_to_pixel_center(pos)
        self.robot.moving_to_next_cell = False
        self.robot.next_target_cell = None
        self.robot.state = "IDLE"

        self.comparison_pair = (self.start_point, self.end_point)
        self.refresh_ao_star_preview()
        self.update_custom_route_preview()
        self.grid_click_mode = "NONE"
        return True, f"Starting point set to {pos}."

    def set_end_point(self, pos: Coord) -> Tuple[bool, str]:
        ok, msg = self.warehouse.is_valid_endpoint(pos)
        if not ok:
            self.log(msg)
            return False, msg

        self.end_point = pos
        self.comparison_pair = (self.start_point, self.end_point)
        self.grid_click_mode = "NONE"

        # If an active order is running, update the final navigation leg seamlessly
        if self.robot.state in ("MOVING", "LOCATING", "CHARGING") or self.paused:
            if self.active_task is not None and self.active_task.action == "NAVIGATE_END":
                self.active_task.target_pos = pos
                self.active_task.description = f"Move to Ending Point {pos}"
                self.robot.destination = pos
                self.robot.current_task = self.active_task.description
                if self.robot.state == "MOVING":
                    self.recalculate_active_route(reason=f"Ending point changed to {pos}")
            else:
                updated_queue = deque(
                    step for step in self.task_queue if step.action != "NAVIGATE_END"
                )
                if pos != self.warehouse.packing_station:
                    updated_queue.append(
                        TaskStep(
                            action="NAVIGATE_END",
                            target_pos=pos,
                            description=f"Move to Ending Point {pos}",
                        )
                    )
                self.task_queue = updated_queue
                self.log(f"Final Ending Point updated to {pos}.")
            self.refresh_ao_star_preview()
            return True, f"Ending point set to {pos}."

        if self.robot.state in ("COMPLETED", "ERROR"):
            self.robot.grid_pos = self.start_point
            self.robot.pixel_pos = grid_to_pixel_center(self.start_point)

        self.task_queue.clear()
        self.active_task = None
        self.paused = False
        self.interrupted_for_charging = False
        self.robot.moving_to_next_cell = False
        self.robot.next_target_cell = None

        self.refresh_ao_star_preview()
        self.update_custom_route_preview()
        return True, f"Ending point set to {pos}."

    def _path_cost_for_aostar(self, src: Coord, dst: Coord) -> float:
        res = self.run_pathfinder(src, dst)
        return res.total_cost if res.found else float("inf")

    def refresh_ao_star_preview(self) -> Optional[TaskPlanSummary]:
        summary = self.task_planner.plan_order(
            self.robot.grid_pos,
            self.selected_order,
            path_cost_fn=self._path_cost_for_aostar,
            final_destination=self.end_point,
        )
        return summary

    def toggle_product_in_order(self, product: str) -> None:
        if self.robot.state in ("MOVING", "LOCATING", "CHARGING") and not self.paused:
            self.log("Pause or Reset simulation before modifying the active order.")
            return
        if product in self.selected_order:
            self.selected_order.remove(product)
        else:
            self.selected_order.append(product)
        self.refresh_ao_star_preview()

    def clear_order(self) -> None:
        if self.robot.state in ("MOVING", "LOCATING", "CHARGING") and not self.paused:
            self.log("Pause or Reset simulation before clearing the order.")
            return
        self.selected_order.clear()
        self.refresh_ao_star_preview()
        self.log("Order cleared. Robot will navigate directly from Starting Point to Ending Point.")

    def start_order(self) -> bool:
        if self.robot.state in ("COMPLETED", "ERROR"):
            self.robot.clear_route()
            self.robot.delivered_products.clear()
            self.robot.grid_pos = self.start_point
            self.robot.pixel_pos = grid_to_pixel_center(self.start_point)

        self.paused = False
        self.task_queue.clear()
        self.active_task = None
        self.interrupted_for_charging = False

        self.robot.pending_products = list(self.selected_order)
        self.robot.collected_products.clear()
        self.robot.delivered_products.clear()

        summary = self.task_planner.plan_order(
            self.robot.grid_pos,
            self.selected_order,
            path_cost_fn=self._path_cost_for_aostar,
            final_destination=self.end_point,
        )

        if not summary.found or not summary.steps:
            self.robot.state = "ERROR"
            self.robot.current_task = f"Error: Unreachable {self.end_point}"
            self.log("AO* could not find a valid task plan (destination unreachable).")
            return False

        self.task_queue = deque(summary.steps)
        self.log(
            f"AO* selected plan: {summary.selected_plan_label} "
            f"(est. cost={summary.total_estimated_cost:.1f}, "
            f"expanded={summary.nodes_expanded} nodes)."
        )
        return self._dispatch_next_task()

    def _find_best_reachable_charger(self, from_pos: Coord) -> Optional[SearchResult]:
        best_res: Optional[SearchResult] = None
        for charger in self.warehouse.charging_stations:
            res = self.run_pathfinder(from_pos, charger)
            if res.found:
                if best_res is None or res.total_cost < best_res.total_cost:
                    best_res = res
        return best_res

    def _dispatch_next_task(self) -> bool:
        if not self.task_queue:
            self.active_task = None
            self.robot.clear_route()
            self.robot.destination = self.end_point
            self.robot.state = "COMPLETED"
            self.robot.current_task = f"Completed at Ending Point {self.end_point}!"
            self.log(f"Simulation completed! Robot arrived at Ending Point {self.end_point}.")
            return True

        step = self.task_queue.popleft()
        self.active_task = step

        if step.action == "LOCATE":
            self.robot.state = "LOCATING"
            self.robot.current_task = step.description
            self.robot.destination = step.target_pos
            self.locate_timer = 0.25
            self.log(f"Task: {step.description}")
            return True

        res = self.run_pathfinder(self.robot.grid_pos, step.target_pos)
        if not res.found:
            self.robot.state = "ERROR"
            self.robot.clear_route()
            self.robot.current_task = f"Unreachable: {step.target_pos}"
            self.log(f"No valid path to {step.target_pos}! Destination is blocked.")
            return False

        self.performance.record_search(res)

        if step.action != "RECHARGE":
            charger_from_dest = self._find_best_reachable_charger(step.target_pos)
            charger_path = charger_from_dest.path if charger_from_dest else []
            safe = (
                charger_from_dest is not None
                and self.robot.battery.can_complete_route_safely(
                    res.path, charger_path, self.warehouse
                )
            )
            if not safe:
                self._interrupt_for_charging(push_back_step=step)
                return True

        self.robot.assign_route(res.path, res.explored, step.target_pos)
        self.robot.state = "MOVING"
        self.robot.current_task = step.description
        if len(res.path) <= 1:
            self._complete_active_navigation_task()
        return True

    def _interrupt_for_charging(self, push_back_step: Optional[TaskStep]) -> None:
        if push_back_step is not None:
            self.task_queue.appendleft(push_back_step)

        charger_res = self._find_best_reachable_charger(self.robot.grid_pos)
        if charger_res is None or not charger_res.found:
            self.robot.state = "ERROR"
            self.robot.clear_route()
            self.robot.current_task = "Battery critical: Charger unreachable!"
            self.log("Low battery and no reachable charging station!")
            return

        self.performance.record_search(charger_res)
        charger_pos = charger_res.path[-1]
        self.interrupted_for_charging = True
        self.active_task = TaskStep(
            action="RECHARGE",
            target_pos=charger_pos,
            description=f"Low Battery ({self.robot.battery.level:.0f}%) -> Routing to Charger {charger_pos}",
        )
        self.robot.assign_route(charger_res.path, charger_res.explored, charger_pos)
        self.robot.state = "MOVING"
        self.robot.current_task = self.active_task.description
        self.log(
            f"Battery reserve insufficient ({self.robot.battery.level:.1f}%). "
            f"Interrupting task to recharge at {charger_pos}."
        )

    def trigger_manual_recharge(self) -> None:
        if self.robot.state == "CHARGING":
            return
        if self.robot.grid_pos in self.warehouse.charging_stations:
            self.robot.state = "CHARGING"
            self.robot.current_task = "Recharging at station..."
            self.log("Robot is already at a charging station. Recharging to 100%.")
            return

        push_back = (
            self.active_task
            if self.active_task and self.active_task.action != "RECHARGE"
            else None
        )
        self.paused = False
        self._interrupt_for_charging(push_back_step=push_back)

    def recalculate_active_route(self, reason: str = "Dynamic obstacle") -> bool:
        if self.robot.destination is None:
            return False

        self.robot.moving_to_next_cell = False
        self.robot.next_target_cell = None

        res = self.run_pathfinder(self.robot.grid_pos, self.robot.destination)
        self.obstacle_manager.record_recalculation()

        if not res.found:
            self.robot.clear_route()
            self.robot.state = "ERROR"
            self.robot.current_task = "Blocked — No valid path!"
            self.log(f"{reason}: Destination {self.robot.destination} is now unreachable!")
            return False

        self.performance.record_search(res)
        self.robot.assign_route(res.path, res.explored, self.robot.destination)
        self.log(
            f"{reason}: Recalculated {self.selected_algorithm} route "
            f"({res.path_length} steps, cost={res.total_cost:.0f})."
        )
        return True

    def _complete_active_navigation_task(self) -> None:
        if self.active_task is None:
            return

        action = self.active_task.action
        if action == "COLLECT" and self.active_task.product:
            self.robot.collect_product(self.active_task.product)
            self.log(
                f"Collected {self.active_task.product} at {self.robot.grid_pos}."
            )
            self._dispatch_next_task()
        elif action == "DELIVER":
            self.robot.deliver_all_collected()
            self.log("Delivered collected products to Packing Station.")
            self._dispatch_next_task()
        elif action == "NAVIGATE_END":
            self.log(f"Reached Ending Point {self.robot.grid_pos}.")
            self._dispatch_next_task()
        elif action == "RECHARGE":
            self.robot.clear_route()
            self.robot.state = "CHARGING"
            self.robot.current_task = f"Recharging at {self.robot.grid_pos}..."
            self.log(f"Arrived at charging station {self.robot.grid_pos}. Recharging...")

    def pause(self) -> None:
        if self.robot.state in ("MOVING", "LOCATING", "CHARGING"):
            self.paused = True
            self.log("Simulation paused.")

    def resume(self) -> None:
        if self.paused:
            self.paused = False
            self.log("Simulation resumed.")

    def toggle_pause(self) -> None:
        if self.paused:
            self.resume()
        else:
            self.pause()

    def reset(self) -> None:
        self.warehouse.reset()
        self.obstacle_manager.reset()
        self.start_point = self.warehouse.start_pos
        self.end_point = self.warehouse.packing_station
        self.grid_click_mode = "NONE"
        self.comparison_pair = (self.start_point, self.end_point)
        self.robot.reset(self.start_point)
        self.performance.reset(self.selected_algorithm)
        self.task_queue.clear()
        self.active_task = None
        self.paused = False
        self.interrupted_for_charging = False
        self.refresh_ao_star_preview()
        self.log("Simulation reset to initial warehouse state.")

    def handle_grid_click(self, cell_pos: Coord) -> Tuple[bool, str]:
        if self.grid_click_mode == "SET_START":
            return self.set_start_point(cell_pos)
        if self.grid_click_mode == "SET_END":
            return self.set_end_point(cell_pos)

        ok, msg = self.obstacle_manager.place_or_toggle_at(
            cell_pos, robot_pos=self.robot.grid_pos
        )
        self.log(msg)
        if (
            ok
            and self.robot.state == "MOVING"
            and self.obstacle_manager.is_remaining_path_blocked(
                self.robot.current_path, self.robot.path_index
            )
        ):
            self.recalculate_active_route(reason="Dynamic obstacle detected on route")
        elif (
            ok
            and self.robot.state in ("IDLE", "ERROR")
            and self.robot.destination == self.end_point
        ):
            self.update_custom_route_preview()
        return ok, msg

    def drop_obstacle_ahead(self) -> None:
        ok, pos, msg = self.obstacle_manager.place_obstacle_ahead(
            self.robot.grid_pos, self.robot.current_path, self.robot.path_index
        )
        self.log(msg)
        if (
            ok
            and self.robot.state == "MOVING"
            and self.obstacle_manager.is_remaining_path_blocked(
                self.robot.current_path, self.robot.path_index
            )
        ):
            self.recalculate_active_route(reason=f"Obstacle dropped ahead at {pos}")

    def run_algorithm_comparison(
        self, start: Optional[Coord] = None, goal: Optional[Coord] = None
    ) -> List[SearchResult]:
        s = start if start is not None else self.start_point
        g = goal if goal is not None else self.end_point

        self.comparison_pair = (s, g)
        self.comparison_results = self.comparison_runner.run_comparison(
            self.warehouse, s, g
        )
        return self.comparison_results

    def update(self, dt_seconds: float) -> None:
        if self.paused:
            return

        if self.robot.state == "LOCATING":
            self.locate_timer -= dt_seconds
            if self.locate_timer <= 0.0:
                self._dispatch_next_task()
            return

        if self.robot.state == "CHARGING":
            full = self.robot.battery.recharge_step()
            if full:
                self.interrupted_for_charging = False
                self.log("Battery recharged to 100%. Resuming unfinished tasks.")
                self._dispatch_next_task()
            return

        if self.robot.state != "MOVING":
            return

        if not self.robot.moving_to_next_cell:
            if self.robot.path_index + 1 >= len(self.robot.current_path):
                self._complete_active_navigation_task()
                return

            if self.obstacle_manager.is_next_step_blocked(
                self.robot.current_path, self.robot.path_index
            ):
                if not self.recalculate_active_route(
                    reason="Blocked cell detected ahead"
                ):
                    return
                if self.robot.path_index + 1 >= len(self.robot.current_path):
                    self._complete_active_navigation_task()
                    return

            if (
                self.active_task is not None
                and self.active_task.action != "RECHARGE"
                and self.robot.battery.is_low()
            ):
                self._interrupt_for_charging(push_back_step=self.active_task)
                return

            self.robot.begin_next_cell_step()

        arrived_cell = self.robot.update_animation(dt_seconds)
        if arrived_cell is not None:
            move_cost = self.warehouse.get_move_cost(arrived_cell)
            self.robot.battery.consume_step(move_cost)
            self.performance.record_step(move_cost)

            if self.robot.path_index + 1 >= len(self.robot.current_path):
                self._complete_active_navigation_task()
