"""
tests/test_warehouse_ai.py
Automated unit & integration tests covering all required project test cases (1-11).
"""

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from algorithms.aostar import AOStarPlanner
from algorithms.astar import astar_search
from algorithms.bfs import bfs_search
from algorithms.greedy import greedy_search
from algorithms.ucs import ucs_search
from simulation import SimulationEngine
from warehouse import Warehouse


class TestWarehouseAI(unittest.TestCase):
    def setUp(self) -> None:
        self.warehouse = Warehouse()

    def test_01_bfs_unobstructed_grid(self) -> None:
        open_grid = [
            ["0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0"],
            ["0", "0", "0", "0", "0"],
        ]
        wh = Warehouse(grid_layout=open_grid, product_shelves={})
        res = bfs_search(wh, (0, 0), (3, 4))
        self.assertTrue(res.found)
        self.assertEqual(res.path[0], (0, 0))
        self.assertEqual(res.path[-1], (3, 4))
        self.assertEqual(res.path_length, 7)

    def test_02_ucs_avoids_high_traffic_cells(self) -> None:
        bfs_res = bfs_search(self.warehouse, (3, 2), (3, 11))
        ucs_res = ucs_search(self.warehouse, (3, 2), (3, 11))
        self.assertTrue(bfs_res.found)
        self.assertTrue(ucs_res.found)
        self.assertLess(ucs_res.total_cost, bfs_res.total_cost)
        self.assertEqual(ucs_res.total_cost, 13.0)

    def test_03_astar_finds_optimal_path(self) -> None:
        ucs_res = ucs_search(self.warehouse, (3, 2), (3, 11))
        astar_res = astar_search(self.warehouse, (3, 2), (3, 11))
        self.assertTrue(astar_res.found)
        self.assertEqual(astar_res.total_cost, ucs_res.total_cost)
        self.assertLessEqual(astar_res.nodes_explored, ucs_res.nodes_explored)

    def test_04_greedy_finds_valid_route(self) -> None:
        res = greedy_search(self.warehouse, (3, 2), (3, 11))
        self.assertTrue(res.found)
        self.assertEqual(res.path[0], (3, 2))
        self.assertEqual(res.path[-1], (3, 11))
        for cell in res.path:
            self.assertTrue(self.warehouse.is_traversable(cell))
        astar_res = astar_search(self.warehouse, (3, 2), (3, 11))
        self.assertGreaterEqual(res.total_cost, astar_res.total_cost)

    def test_05_aostar_selects_optimal_task_plan(self) -> None:
        planner = AOStarPlanner(self.warehouse)
        res = planner.solve(self.warehouse.start_pos, ["Laptop", "Book"])
        self.assertTrue(res.found)
        self.assertGreaterEqual(len(res.subtasks), 5)
        actions = [s["action"] for s in res.subtasks]
        self.assertIn("LOCATE", actions)
        self.assertIn("COLLECT", actions)
        self.assertEqual(actions[-1], "DELIVER")
        best_alt_cost = min(cost for _, cost, _ in res.alternative_plans)
        self.assertAlmostEqual(res.total_cost, best_alt_cost, places=5)

    def test_06_robot_avoids_blocked_cells(self) -> None:
        for algo_fn in (bfs_search, ucs_search, astar_search, greedy_search):
            res = algo_fn(self.warehouse, (1, 1), (10, 7))
            self.assertTrue(res.found)
            for cell in res.path:
                self.assertFalse(self.warehouse.is_blocked(cell))

    def test_07_dynamic_obstacle_triggers_recalculation(self) -> None:
        engine = SimulationEngine()
        engine.selected_order = ["Laptop"]
        self.assertTrue(engine.start_order())

        engine.update(0.3)
        self.assertEqual(engine.robot.state, "MOVING")
        self.assertGreater(len(engine.robot.current_path), 2)

        blocked_cell = engine.robot.current_path[1]
        ok, _ = engine.handle_grid_click(blocked_cell)
        self.assertTrue(ok)
        self.assertEqual(engine.obstacle_manager.recalculations, 1)
        self.assertNotIn(blocked_cell, engine.robot.current_path)

    def test_08_battery_recharge_and_resume_preserves_inventory(self) -> None:
        engine = SimulationEngine()
        engine.selected_order = ["Laptop", "Book"]
        self.assertTrue(engine.start_order())

        engine.update(0.3)
        engine.robot.collect_product("Laptop")
        engine.robot.battery.level = 18.0

        engine.update(0.05)
        self.assertIsNotNone(engine.active_task)
        self.assertEqual(engine.active_task.action, "RECHARGE")
        self.assertIn("Laptop", engine.robot.collected_products)

        charger_pos = engine.active_task.target_pos
        engine.robot.grid_pos = charger_pos
        engine.robot.state = "CHARGING"
        for _ in range(100):
            engine.update(0.05)
            if engine.robot.state != "CHARGING":
                break

        self.assertAlmostEqual(engine.robot.battery.level, 100.0, places=1)
        self.assertIn("Laptop", engine.robot.collected_products)
        self.assertNotEqual(engine.robot.state, "ERROR")

    def test_09_unreachable_destination_handled_gracefully(self) -> None:
        engine = SimulationEngine()
        for cell in [(9, 7), (10, 6), (10, 8)]:
            engine.warehouse.add_dynamic_obstacle(cell)

        res = astar_search(engine.warehouse, (1, 1), (10, 7))
        self.assertFalse(res.found)
        self.assertEqual(res.path, [])

        engine.selected_order = ["Laptop"]
        started = engine.start_order()
        self.assertFalse(started)
        self.assertEqual(engine.robot.state, "ERROR")

    def test_10_custom_start_and_end_point_validation(self) -> None:
        engine = SimulationEngine()
        orig_start = engine.start_point
        orig_end = engine.end_point

        for bad_pos in [(0, 0), (3, 2), (-1, 5), (99, 99)]:
            ok_s, _ = engine.set_start_point(bad_pos)
            ok_e, _ = engine.set_end_point(bad_pos)
            self.assertFalse(ok_s)
            self.assertFalse(ok_e)

        self.assertEqual(engine.start_point, orig_start)
        self.assertEqual(engine.end_point, orig_end)

        engine.warehouse.add_dynamic_obstacle((1, 3))
        ok_dyn, _ = engine.set_end_point((1, 3))
        self.assertFalse(ok_dyn)

    def test_11_custom_start_end_updates_all_pathfinders(self) -> None:
        engine = SimulationEngine()

        ok_s, _ = engine.set_start_point((3, 1))
        ok_e, _ = engine.set_end_point((3, 12))
        self.assertTrue(ok_s)
        self.assertTrue(ok_e)
        self.assertEqual(engine.robot.grid_pos, (3, 1))
        self.assertEqual(engine.robot.destination, (3, 12))
        self.assertEqual(engine.robot.current_path[0], (3, 1))
        self.assertEqual(engine.robot.current_path[-1], (3, 12))

        for algo in ("BFS", "UCS", "A*", "Greedy"):
            engine.set_algorithm(algo)
            self.assertEqual(engine.robot.current_path[0], (3, 1))
            self.assertEqual(engine.robot.current_path[-1], (3, 12))

        results = engine.run_algorithm_comparison()
        self.assertEqual(engine.comparison_pair, ((3, 1), (3, 12)))
        self.assertEqual(len(results), 4)
        for res in results:
            self.assertTrue(res.found)
            self.assertEqual(res.path[0], (3, 1))
            self.assertEqual(res.path[-1], (3, 12))

    def test_12_order_delivers_to_packing_then_custom_ending_point(self) -> None:
        """Test 12: Collect products -> Packing Station (P) -> custom Ending Point (E) -> COMPLETED."""
        engine = SimulationEngine()
        self.assertTrue(engine.set_start_point((1, 2))[0])
        self.assertTrue(engine.set_end_point((1, 13))[0])
        engine.selected_order = ["Laptop"]
        self.assertTrue(engine.start_order())

        saw_packing_delivery = False
        completed_only_at_end = False

        for _ in range(2500):
            engine.update(0.05)
            if (
                engine.robot.grid_pos == engine.warehouse.packing_station
                and "Laptop" in engine.robot.delivered_products
            ):
                saw_packing_delivery = True
                self.assertNotEqual(engine.robot.state, "COMPLETED")
            if engine.robot.state == "COMPLETED":
                completed_only_at_end = engine.robot.grid_pos == (1, 13)
                break

        self.assertTrue(saw_packing_delivery)
        self.assertTrue(completed_only_at_end)
        self.assertEqual(engine.robot.state, "COMPLETED")
        self.assertEqual(engine.robot.grid_pos, (1, 13))

    def test_13_empty_order_navigates_directly_start_to_end(self) -> None:
        """Test 13: With no products selected, robot navigates directly from S to E across all pathfinders."""
        for algo in ("BFS", "UCS", "A*", "Greedy"):
            engine = SimulationEngine()
            engine.set_algorithm(algo)
            self.assertTrue(engine.set_start_point((1, 1))[0])
            self.assertTrue(engine.set_end_point((5, 12))[0])
            engine.clear_order()
            self.assertTrue(engine.start_order())

            for _ in range(1500):
                engine.update(0.05)
                if engine.robot.state == "COMPLETED":
                    break

            self.assertEqual(engine.robot.state, "COMPLETED")
            self.assertEqual(engine.robot.grid_pos, (5, 12))

    def test_14_dynamic_obstacle_and_recharge_during_final_leg(self) -> None:
        """Test 14: Obstacles and low-battery recharge on final leg to Ending Point still reach E."""
        engine = SimulationEngine()
        self.assertTrue(engine.set_start_point((1, 1))[0])
        self.assertTrue(engine.set_end_point((1, 13))[0])
        engine.clear_order()
        self.assertTrue(engine.start_order())
        self.assertEqual(engine.robot.state, "MOVING")
        self.assertGreater(len(engine.robot.current_path), 2)

        # Place obstacle directly on the active path to Ending Point
        blocked = engine.robot.current_path[2]
        ok, _ = engine.handle_grid_click(blocked)
        self.assertTrue(ok)
        self.assertEqual(engine.obstacle_manager.recalculations, 1)
        self.assertNotIn(blocked, engine.robot.current_path)

        # Trigger low battery mid-route to verify charger detour + resumption to (1, 13)
        engine.robot.battery.level = 17.0
        for _ in range(3000):
            engine.update(0.05)
            if engine.robot.state == "COMPLETED":
                break

        self.assertEqual(engine.robot.state, "COMPLETED")
        self.assertEqual(engine.robot.grid_pos, (1, 13))


if __name__ == "__main__":
    unittest.main(verbosity=2)
