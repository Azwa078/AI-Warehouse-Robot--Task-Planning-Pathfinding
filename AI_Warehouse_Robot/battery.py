"""
battery.py
Battery management system for the warehouse robot.
"""

from typing import List, Tuple

from config import (
    BATTERY_DRAIN_HIGH_TRAFFIC,
    BATTERY_DRAIN_NORMAL,
    COLORS,
    COST_HIGH_TRAFFIC,
    INITIAL_BATTERY,
    LOW_BATTERY_THRESHOLD,
    RECHARGE_RATE_PER_TICK,
    SAFETY_RESERVE,
)

Coord = Tuple[int, int]


class BatteryManager:
    def __init__(self) -> None:
        self.level: float = INITIAL_BATTERY
        self.low_threshold: float = LOW_BATTERY_THRESHOLD
        self.safety_reserve: float = SAFETY_RESERVE
        self.total_consumed: float = 0.0
        self.recharge_cycles: int = 0

    def reset(self) -> None:
        self.level = INITIAL_BATTERY
        self.total_consumed = 0.0
        self.recharge_cycles = 0

    def step_drain_for_cost(self, cell_move_cost: int) -> float:
        if cell_move_cost >= COST_HIGH_TRAFFIC:
            return BATTERY_DRAIN_HIGH_TRAFFIC
        return BATTERY_DRAIN_NORMAL

    def consume_step(self, cell_move_cost: int) -> float:
        drain = self.step_drain_for_cost(cell_move_cost)
        actual_drain = min(self.level, drain)
        self.level = max(0.0, self.level - drain)
        self.total_consumed += actual_drain
        return actual_drain

    def estimate_path_drain(self, path: List[Coord], warehouse) -> float:
        if len(path) <= 1:
            return 0.0
        return sum(
            self.step_drain_for_cost(warehouse.get_move_cost(cell)) for cell in path[1:]
        )

    def is_low(self) -> bool:
        return self.level <= self.low_threshold

    def can_complete_route_safely(
        self,
        path_to_dest: List[Coord],
        path_dest_to_charger: List[Coord],
        warehouse,
    ) -> bool:
        if self.is_low():
            return False
        drain_to_dest = self.estimate_path_drain(path_to_dest, warehouse)
        drain_to_charger = self.estimate_path_drain(path_dest_to_charger, warehouse)
        projected_remaining = self.level - (drain_to_dest + drain_to_charger)
        return projected_remaining >= self.safety_reserve

    def recharge_step(self, rate: float = RECHARGE_RATE_PER_TICK) -> bool:
        if self.level < 100.0:
            self.level = min(100.0, self.level + rate)
        if self.level >= 100.0:
            self.recharge_cycles += 1
            return True
        return False

    def get_indicator_color(self) -> Tuple[int, int, int]:
        if self.level > 50.0:
            return COLORS["accent_green"]
        if self.level > self.low_threshold:
            return COLORS["accent_amber"]
        return COLORS["accent_red"]
