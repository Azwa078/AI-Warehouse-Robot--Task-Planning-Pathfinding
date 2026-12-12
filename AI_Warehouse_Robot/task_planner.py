"""
task_planner.py
Converts AO* AND-OR solution graphs into concrete executable TaskSteps.
"""

from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from algorithms.aostar import AOStarPlanner, AOStarResult

Coord = Tuple[int, int]


@dataclass
class TaskStep:
    action: str  # "LOCATE", "COLLECT", "DELIVER", "RECHARGE"
    target_pos: Coord
    description: str
    product: Optional[str] = None
    estimated_cost: float = 0.0


@dataclass
class TaskPlanSummary:
    found: bool
    selected_plan_label: str
    total_estimated_cost: float
    nodes_expanded: int
    execution_time_ms: float
    steps: List[TaskStep] = field(default_factory=list)
    alternative_plans: List[Tuple[str, float, bool]] = field(default_factory=list)
    solution_tree_lines: List[str] = field(default_factory=list)


class TaskPlanner:
    def __init__(self, warehouse) -> None:
        self.warehouse = warehouse
        self.last_summary: Optional[TaskPlanSummary] = None

    def plan_order(
        self,
        robot_pos: Coord,
        order: List[str],
        path_cost_fn: Optional[Callable[[Coord, Coord], float]] = None,
        final_destination: Optional[Coord] = None,
    ) -> TaskPlanSummary:
        planner = AOStarPlanner(self.warehouse, path_cost_fn=path_cost_fn)
        result: AOStarResult = planner.solve(
            robot_pos, order, final_destination=final_destination
        )

        steps: List[TaskStep] = []
        for item in result.subtasks:
            steps.append(
                TaskStep(
                    action=item["action"],
                    target_pos=item["target_pos"],
                    description=item["description"],
                    product=item["product"],
                    estimated_cost=item["estimated_cost"],
                )
            )

        summary = TaskPlanSummary(
            found=result.found,
            selected_plan_label=result.selected_plan_label,
            total_estimated_cost=result.total_cost,
            nodes_expanded=result.nodes_expanded,
            execution_time_ms=result.execution_time_ms,
            steps=steps,
            alternative_plans=result.alternative_plans,
            solution_tree_lines=result.solution_tree_lines,
        )
        self.last_summary = summary
        return summary
