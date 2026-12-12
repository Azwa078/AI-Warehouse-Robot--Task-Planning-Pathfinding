"""
ui.py
Pygame Desktop Interface for the AI Warehouse Robot Simulation.
"""

from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple
import pygame

from config import (
    CELL_CHARGER,
    CELL_DYNAMIC_OBSTACLE,
    CELL_HIGH_TRAFFIC,
    CELL_PACKING,
    CELL_ROBOT_START,
    CELL_SHELF,
    CELL_SIZE,
    CELL_WALL,
    COLORS,
    GRID_COLS,
    GRID_ROWS,
    GRID_ORIGIN_X,
    GRID_ORIGIN_Y,
    PATHFINDING_ALGORITHMS,
    PRODUCT_SHELVES,
    PRODUCT_SHORT_CODES,
    RIGHT_PANEL_WIDTH,
    RIGHT_PANEL_X,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)


@dataclass
class UIButton:
    rect: pygame.Rect
    label: str
    on_click: Callable[[], None]
    active: bool = False
    disabled: bool = False
    bg_color: Optional[Tuple[int, int, int]] = None


class WarehouseUI:
    def __init__(self, screen: pygame.Surface, engine) -> None:
        self.screen = screen
        self.engine = engine

        pygame.font.init()
        self.font_title = pygame.font.SysFont("segoeui", 20, bold=True)
        self.font_heading = pygame.font.SysFont("segoeui", 15, bold=True)
        self.font_body = pygame.font.SysFont("segoeui", 13)
        self.font_small = pygame.font.SysFont("segoeui", 11)
        self.font_cell = pygame.font.SysFont("consolas", 12, bold=True)
        self.font_cell_small = pygame.font.SysFont("consolas", 10, bold=True)

        self.buttons: List[UIButton] = []
        self.modal_buttons: List[UIButton] = []
        self.show_comparison_modal: bool = False
        self.show_aostar_modal: bool = False

        self.explored_surface = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
        self.explored_surface.fill(COLORS["explored_overlay"])

    def _draw_card(self, x: int, y: int, w: int, h: int, title: str = "") -> None:
        rect = pygame.Rect(x, y, w, h)
        pygame.draw.rect(self.screen, COLORS["card_bg"], rect, border_radius=8)
        pygame.draw.rect(self.screen, COLORS["card_border"], rect, width=1, border_radius=8)
        if title:
            surf = self.font_heading.render(title, True, COLORS["text_primary"])
            self.screen.blit(surf, (x + 12, y + 8))

    def _draw_button(self, btn: UIButton, mouse_pos: Tuple[int, int]) -> None:
        hovered = btn.rect.collidepoint(mouse_pos) and not btn.disabled
        if btn.disabled:
            color = COLORS["button_disabled"]
        elif btn.active:
            color = COLORS["button_active"]
        elif btn.bg_color is not None:
            color = btn.bg_color
            if hovered:
                color = tuple(min(255, c + 22) for c in color)
        elif hovered:
            color = COLORS["button_hover"]
        else:
            color = COLORS["button_bg"]

        pygame.draw.rect(self.screen, color, btn.rect, border_radius=6)
        border_col = COLORS["accent_cyan"] if btn.active else COLORS["card_border"]
        pygame.draw.rect(self.screen, border_col, btn.rect, width=1, border_radius=6)

        text_col = COLORS["text_muted"] if btn.disabled else COLORS["text_primary"]
        txt = self.font_body.render(btn.label, True, text_col)
        txt_rect = txt.get_rect(center=btn.rect.center)
        self.screen.blit(txt, txt_rect)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.show_comparison_modal = False
                self.show_aostar_modal = False
                if self.engine.grid_click_mode != "NONE":
                    self.engine.set_grid_click_mode("NONE")
            elif event.key == pygame.K_SPACE:
                self.engine.toggle_pause()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            if self.show_comparison_modal or self.show_aostar_modal:
                for btn in self.modal_buttons:
                    if btn.rect.collidepoint(pos) and not btn.disabled:
                        btn.on_click()
                        return
                return

            for btn in self.buttons:
                if btn.rect.collidepoint(pos) and not btn.disabled:
                    btn.on_click()
                    return

            gx = pos[0] - GRID_ORIGIN_X
            gy = pos[1] - GRID_ORIGIN_Y
            if 0 <= gx < GRID_COLS * CELL_SIZE and 0 <= gy < GRID_ROWS * CELL_SIZE:
                col = gx // CELL_SIZE
                row = gy // CELL_SIZE
                if self.engine.grid_click_mode in ("OBSTACLE", "SET_START", "SET_END"):
                    self.engine.handle_grid_click((row, col))
                else:
                    self.engine.log(
                        f"Clicked cell ({row}, {col}). Select 'Set Starting Point', "
                        "'Set Ending Point', or 'Place Obstacle' first."
                    )

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            pos = event.pos
            gx = pos[0] - GRID_ORIGIN_X
            gy = pos[1] - GRID_ORIGIN_Y
            if 0 <= gx < GRID_COLS * CELL_SIZE and 0 <= gy < GRID_ROWS * CELL_SIZE:
                col = gx // CELL_SIZE
                row = gy // CELL_SIZE
                if self.engine.grid_click_mode in ("SET_START", "SET_END"):
                    self.engine.grid_click_mode = "NONE"
                self.engine.handle_grid_click((row, col))

    def _open_comparison_modal(self) -> None:
        self.engine.run_algorithm_comparison()
        self.show_aostar_modal = False
        self.show_comparison_modal = True

    def _open_aostar_modal(self) -> None:
        self.engine.refresh_ao_star_preview()
        self.show_comparison_modal = False
        self.show_aostar_modal = True

    def _toggle_obstacle_mode(self) -> None:
        self.engine.set_grid_click_mode("OBSTACLE")

    def render(self) -> None:
        self.screen.fill(COLORS["bg"])
        mouse_pos = pygame.mouse.get_pos()
        self.buttons.clear()
        self.modal_buttons.clear()

        self._render_header()
        self._render_grid(mouse_pos)
        self._render_legend_and_log()
        self._render_right_dashboard(mouse_pos)

        if self.show_comparison_modal:
            self._render_comparison_modal(mouse_pos)
        elif self.show_aostar_modal:
            self._render_aostar_modal(mouse_pos)

        pygame.display.flip()

    def _render_header(self) -> None:
        rect = pygame.Rect(GRID_ORIGIN_X, 12, GRID_COLS * CELL_SIZE, 46)
        pygame.draw.rect(self.screen, COLORS["card_bg"], rect, border_radius=8)
        pygame.draw.rect(self.screen, COLORS["card_border"], rect, width=1, border_radius=8)

        title = self.font_title.render(
            "AI WAREHOUSE ROBOT — TASK PLANNING & PATHFINDING",
            True,
            COLORS["text_primary"],
        )
        self.screen.blit(title, (GRID_ORIGIN_X + 14, 22))

        mode_txt = f"Planner: AO*  |  Pathfinder: {self.engine.selected_algorithm}"
        badge = self.font_heading.render(mode_txt, True, COLORS["accent_cyan"])
        self.screen.blit(badge, (GRID_ORIGIN_X + GRID_COLS * CELL_SIZE - badge.get_width() - 14, 25))

    def _render_grid(self, mouse_pos: Tuple[int, int]) -> None:
        wh = self.engine.warehouse
        robot = self.engine.robot

        for r in range(wh.rows):
            for c in range(wh.cols):
                x = GRID_ORIGIN_X + c * CELL_SIZE
                y = GRID_ORIGIN_Y + r * CELL_SIZE
                cell_rect = pygame.Rect(x, y, CELL_SIZE, CELL_SIZE)
                ctype = wh.get_cell_type((r, c))

                if ctype == CELL_WALL:
                    col = COLORS["cell_wall"]
                elif ctype == CELL_HIGH_TRAFFIC:
                    col = COLORS["cell_high_traffic"]
                elif ctype == CELL_ROBOT_START:
                    col = COLORS["cell_start"]
                elif ctype == CELL_SHELF:
                    col = COLORS["cell_shelf"]
                elif ctype == CELL_CHARGER:
                    col = COLORS["cell_charger"]
                elif ctype == CELL_PACKING:
                    col = COLORS["cell_packing"]
                elif ctype == CELL_DYNAMIC_OBSTACLE:
                    col = COLORS["cell_dynamic"]
                else:
                    col = COLORS["cell_open"]

                pygame.draw.rect(self.screen, col, cell_rect)

                if (r, c) in robot.explored_cells and ctype not in (CELL_WALL, CELL_DYNAMIC_OBSTACLE):
                    self.screen.blit(self.explored_surface, (x, y))

                pygame.draw.rect(self.screen, COLORS["grid_line"], cell_rect, width=1)

                if ctype == CELL_ROBOT_START:
                    lbl = self.font_cell.render("R", True, (15, 23, 42))
                    self.screen.blit(lbl, (x + 4, y + 3))
                elif ctype == CELL_CHARGER:
                    lbl = self.font_cell.render("CHG", True, (6, 78, 59))
                    self.screen.blit(lbl, lbl.get_rect(center=cell_rect.center))
                elif ctype == CELL_PACKING:
                    lbl = self.font_cell.render("PACK", True, (113, 63, 18))
                    self.screen.blit(lbl, lbl.get_rect(center=cell_rect.center))
                elif ctype == CELL_HIGH_TRAFFIC:
                    lbl = self.font_cell_small.render("5", True, (124, 45, 18))
                    self.screen.blit(lbl, (x + 4, y + 3))
                elif ctype == CELL_DYNAMIC_OBSTACLE:
                    lbl = self.font_cell.render("OBS", True, (255, 255, 255))
                    self.screen.blit(lbl, lbl.get_rect(center=cell_rect.center))
                elif ctype == CELL_SHELF:
                    prod = wh.get_product_at((r, c))
                    code = PRODUCT_SHORT_CODES.get(prod, "SHF")
                    lbl1 = self.font_cell_small.render("S", True, (59, 7, 100))
                    lbl2 = self.font_cell_small.render(code, True, (59, 7, 100))
                    self.screen.blit(lbl1, (x + 4, y + 3))
                    self.screen.blit(lbl2, lbl2.get_rect(center=(x + CELL_SIZE // 2, y + 32)))

        # Selected Starting Point: Green (S) and Ending Point: Red (E)
        sr, sc = self.engine.start_point
        sx = GRID_ORIGIN_X + sc * CELL_SIZE
        sy = GRID_ORIGIN_Y + sr * CELL_SIZE
        pygame.draw.rect(
            self.screen,
            COLORS["accent_green"],
            pygame.Rect(sx + 2, sy + 2, CELL_SIZE - 4, CELL_SIZE - 4),
            width=3,
            border_radius=4,
        )
        s_badge = pygame.Rect(sx + CELL_SIZE - 19, sy + 2, 17, 15)
        pygame.draw.rect(self.screen, COLORS["accent_green"], s_badge, border_radius=3)
        s_lbl = self.font_cell_small.render("S", True, (15, 23, 42))
        self.screen.blit(s_lbl, s_lbl.get_rect(center=s_badge.center))

        er, ec = self.engine.end_point
        ex = GRID_ORIGIN_X + ec * CELL_SIZE
        ey = GRID_ORIGIN_Y + er * CELL_SIZE
        pygame.draw.rect(
            self.screen,
            COLORS["accent_red"],
            pygame.Rect(ex + 2, ey + 2, CELL_SIZE - 4, CELL_SIZE - 4),
            width=3,
            border_radius=4,
        )
        e_badge = pygame.Rect(ex + CELL_SIZE - 19, ey + CELL_SIZE - 17, 17, 15)
        pygame.draw.rect(self.screen, COLORS["accent_red"], e_badge, border_radius=3)
        e_lbl = self.font_cell_small.render("E", True, (255, 255, 255))
        self.screen.blit(e_lbl, e_lbl.get_rect(center=e_badge.center))

        if len(robot.current_path) >= 2:
            points = [
                (
                    GRID_ORIGIN_X + c * CELL_SIZE + CELL_SIZE // 2,
                    GRID_ORIGIN_Y + r * CELL_SIZE + CELL_SIZE // 2,
                )
                for r, c in robot.current_path
            ]
            pygame.draw.lines(self.screen, COLORS["path_line"], False, points, 4)
            for pt in points[1:]:
                pygame.draw.circle(self.screen, COLORS["path_node"], pt, 5)

        if robot.destination is not None:
            dr, dc = robot.destination
            dest_rect = pygame.Rect(
                GRID_ORIGIN_X + dc * CELL_SIZE + 3,
                GRID_ORIGIN_Y + dr * CELL_SIZE + 3,
                CELL_SIZE - 6,
                CELL_SIZE - 6,
            )
            pygame.draw.rect(self.screen, COLORS["accent_red"], dest_rect, width=3, border_radius=5)

        if self.engine.grid_click_mode in ("OBSTACLE", "SET_START", "SET_END"):
            gx = mouse_pos[0] - GRID_ORIGIN_X
            gy = mouse_pos[1] - GRID_ORIGIN_Y
            if 0 <= gx < GRID_COLS * CELL_SIZE and 0 <= gy < GRID_ROWS * CELL_SIZE:
                hr, hc = gy // CELL_SIZE, gx // CELL_SIZE
                hrect = pygame.Rect(
                    GRID_ORIGIN_X + hc * CELL_SIZE + 2,
                    GRID_ORIGIN_Y + hr * CELL_SIZE + 2,
                    CELL_SIZE - 4,
                    CELL_SIZE - 4,
                )
                hover_col = (
                    COLORS["accent_green"]
                    if self.engine.grid_click_mode == "SET_START"
                    else COLORS["accent_red"]
                )
                pygame.draw.rect(self.screen, hover_col, hrect, width=2)

        rx, ry = int(robot.pixel_pos[0]), int(robot.pixel_pos[1])
        pygame.draw.circle(self.screen, COLORS["robot_ring"], (rx, ry), 18)
        pygame.draw.circle(self.screen, COLORS["robot_body"], (rx, ry), 14)
        bat_col = robot.battery.get_indicator_color()
        pygame.draw.circle(self.screen, bat_col, (rx, ry), 5)

    def _render_legend_and_log(self) -> None:
        w = GRID_COLS * CELL_SIZE
        leg_y = GRID_ORIGIN_Y + GRID_ROWS * CELL_SIZE + 8
        pygame.draw.rect(self.screen, COLORS["card_bg"], (GRID_ORIGIN_X, leg_y, w, 34), border_radius=6)
        items = [
            ("Open(1)", COLORS["cell_open"]),
            ("Wall", COLORS["cell_wall"]),
            ("Traffic(5)", COLORS["cell_high_traffic"]),
            ("Start(S)", COLORS["accent_green"]),
            ("End(E)", COLORS["accent_red"]),
            ("Shelf", COLORS["cell_shelf"]),
            ("Charger", COLORS["cell_charger"]),
            ("Packing", COLORS["cell_packing"]),
            ("Explored", (56, 189, 248)),
            ("Path", COLORS["path_node"]),
        ]
        cx = GRID_ORIGIN_X + 10
        for label, col in items:
            pygame.draw.rect(self.screen, col, (cx, leg_y + 10, 14, 14), border_radius=3)
            txt = self.font_small.render(label, True, COLORS["text_primary"])
            self.screen.blit(txt, (cx + 18, leg_y + 10))
            cx += 18 + txt.get_width() + 10

        log_y = leg_y + 40
        log_h = WINDOW_HEIGHT - log_y - 12
        self._draw_card(GRID_ORIGIN_X, log_y, w, log_h, "AO* Task Plan & Simulation Log")

        summary = self.engine.task_planner.last_summary
        if summary and summary.found:
            plan_str = (
                f"AO* Selected: {summary.selected_plan_label} | "
                f"Est. Cost: {summary.total_estimated_cost:.1f} | "
                f"Subtasks: {len(summary.steps)}"
            )
            p_surf = self.font_body.render(plan_str[:110], True, COLORS["accent_cyan"])
            self.screen.blit(p_surf, (GRID_ORIGIN_X + 12, log_y + 30))
        else:
            p_surf = self.font_body.render(
                "AO* Plan: Select products to compute task graph.", True, COLORS["text_muted"]
            )
            self.screen.blit(p_surf, (GRID_ORIGIN_X + 12, log_y + 30))

        recent = self.engine.event_log[-2:]
        for idx, line in enumerate(recent):
            col = COLORS["text_primary"] if idx == len(recent) - 1 else COLORS["text_muted"]
            lsurf = self.font_body.render(f"> {line}"[:115], True, col)
            self.screen.blit(lsurf, (GRID_ORIGIN_X + 12, log_y + 52 + idx * 18))

    def _render_right_dashboard(self, mouse_pos: Tuple[int, int]) -> None:
        rx = RIGHT_PANEL_X
        rw = RIGHT_PANEL_WIDTH
        robot = self.engine.robot

        self._draw_card(rx, 12, rw, 110, "Robot Status & Battery")
        state_text = "PAUSED" if self.engine.paused else robot.state
        state_color = COLORS["accent_green"]
        if state_text in ("ERROR",):
            state_color = COLORS["accent_red"]
        elif state_text in ("PAUSED", "CHARGING"):
            state_color = COLORS["accent_amber"]
        elif state_text == "IDLE":
            state_color = COLORS["text_muted"]

        badge_rect = pygame.Rect(rx + rw - 110, 19, 98, 22)
        pygame.draw.rect(self.screen, state_color, badge_rect, border_radius=5)
        b_lbl = self.font_small.render(state_text, True, (15, 23, 42))
        self.screen.blit(b_lbl, b_lbl.get_rect(center=badge_rect.center))

        pos_str = (
            f"Pos: {robot.grid_pos}  |  Next: {robot.destination if robot.destination else '-'}  |  "
            f"Final: {self.engine.end_point}"
        )
        self.screen.blit(self.font_body.render(pos_str, True, COLORS["text_primary"]), (rx + 12, 36))

        task_surf = self.font_body.render(
            f"Task: {robot.current_task}"[:66], True, COLORS["accent_cyan"]
        )
        self.screen.blit(task_surf, (rx + 12, 58))

        bar_x, bar_y, bar_w, bar_h = rx + 12, 86, rw - 95, 20
        pygame.draw.rect(self.screen, (20, 26, 36), (bar_x, bar_y, bar_w, bar_h), border_radius=5)
        fill_w = int((robot.battery.level / 100.0) * bar_w)
        if fill_w > 0:
            pygame.draw.rect(
                self.screen,
                robot.battery.get_indicator_color(),
                (bar_x, bar_y, fill_w, bar_h),
                border_radius=5,
            )
        thresh_x = bar_x + int(0.20 * bar_w)
        pygame.draw.line(self.screen, (255, 255, 255), (thresh_x, bar_y), (thresh_x, bar_y + bar_h), 2)
        pygame.draw.rect(self.screen, COLORS["card_border"], (bar_x, bar_y, bar_w, bar_h), width=1, border_radius=5)

        bat_txt = self.font_heading.render(f"{robot.battery.level:.1f}%", True, COLORS["text_primary"])
        self.screen.blit(bat_txt, (bar_x + bar_w + 10, bar_y))

        self._draw_card(rx, 128, rw, 172, "Order Management (Multi-Product)")
        products = list(PRODUCT_SHELVES.keys())
        btn_w = 114
        btn_h = 28
        for idx, prod in enumerate(products):
            row_i = idx // 4
            col_i = idx % 4
            bx = rx + 12 + col_i * (btn_w + 6)
            by = 160 + row_i * (btn_h + 6)
            btn = UIButton(
                rect=pygame.Rect(bx, by, btn_w, btn_h),
                label=prod,
                on_click=lambda p=prod: self.engine.toggle_product_in_order(p),
                active=(prod in self.engine.selected_order),
            )
            self.buttons.append(btn)
            self._draw_button(btn, mouse_pos)

        clr_btn = UIButton(
            rect=pygame.Rect(rx + 12 + 1 * (btn_w + 6), 194, btn_w, btn_h),
            label="Clear Order",
            on_click=self.engine.clear_order,
            bg_color=(127, 29, 29),
        )
        self.buttons.append(clr_btn)
        self._draw_button(clr_btn, mouse_pos)

        sel_str = ", ".join(self.engine.selected_order) if self.engine.selected_order else "None"
        pend_str = ", ".join(robot.pending_products) if robot.pending_products else "None"
        col_str = ", ".join(robot.collected_products) if robot.collected_products else "None"
        del_str = ", ".join(robot.delivered_products) if robot.delivered_products else "None"

        self.screen.blit(self.font_small.render(f"Order Queue: {sel_str}", True, COLORS["text_primary"]), (rx + 12, 232))
        self.screen.blit(self.font_small.render(f"Pending: {pend_str}", True, COLORS["accent_amber"]), (rx + 12, 250))
        self.screen.blit(
            self.font_small.render(f"Collected: {col_str}  |  Delivered: {del_str}", True, COLORS["accent_green"]),
            (rx + 12, 268),
        )

        self._draw_card(rx, 306, rw, 106, "AI Algorithm Selection")
        algo_w = 114
        for idx, algo in enumerate(PATHFINDING_ALGORITHMS):
            bx = rx + 12 + idx * (algo_w + 6)
            btn = UIButton(
                rect=pygame.Rect(bx, 338, algo_w, 30),
                label=algo,
                on_click=lambda a=algo: self.engine.set_algorithm(a),
                active=(self.engine.selected_algorithm == algo),
            )
            self.buttons.append(btn)
            self._draw_button(btn, mouse_pos)

        ao_btn = UIButton(
            rect=pygame.Rect(rx + 12, 374, 234, 28),
            label="AO* Task Plan Inspector",
            on_click=self._open_aostar_modal,
            bg_color=(107, 33, 168),
        )
        cmp_btn = UIButton(
            rect=pygame.Rect(rx + 256, 374, 234, 28),
            label="Compare Algorithms (BFS/UCS/A*/Greedy)",
            on_click=self._open_comparison_modal,
            bg_color=(14, 116, 144),
        )
        self.buttons.extend([ao_btn, cmp_btn])
        self._draw_button(ao_btn, mouse_pos)
        self._draw_button(cmp_btn, mouse_pos)

        self._draw_card(rx, 418, rw, 144, "Simulation Controls")
        cw = 154
        pause_label = "Resume" if self.engine.paused else "Pause"
        controls = [
            ("Start Order", self.engine.start_order, False, (21, 128, 61)),
            (pause_label, self.engine.toggle_pause, False, None),
            ("Reset", self.engine.reset, False, (127, 29, 29)),
            (
                "Place Obstacle",
                self._toggle_obstacle_mode,
                self.engine.obstacle_placement_mode,
                None,
            ),
            ("Drop Ahead", self.engine.drop_obstacle_ahead, False, (180, 83, 9)),
            ("Recharge", self.engine.trigger_manual_recharge, False, (22, 101, 52)),
        ]
        for idx, (lbl, cb, active, bg) in enumerate(controls):
            r_i = idx // 3
            c_i = idx % 3
            bx = rx + 12 + c_i * (cw + 8)
            by = 448 + r_i * 34
            btn = UIButton(
                rect=pygame.Rect(bx, by, cw, 28),
                label=lbl,
                on_click=cb,
                active=active,
                bg_color=bg,
            )
            self.buttons.append(btn)
            self._draw_button(btn, mouse_pos)

        set_start_btn = UIButton(
            rect=pygame.Rect(rx + 12, 516, 234, 28),
            label="Set Starting Point",
            on_click=lambda: self.engine.set_grid_click_mode("SET_START"),
            active=(self.engine.grid_click_mode == "SET_START"),
            bg_color=(21, 128, 61),
        )
        set_end_btn = UIButton(
            rect=pygame.Rect(rx + 256, 516, 234, 28),
            label="Set Ending Point",
            on_click=lambda: self.engine.set_grid_click_mode("SET_END"),
            active=(self.engine.grid_click_mode == "SET_END"),
            bg_color=(153, 27, 27),
        )
        self.buttons.extend([set_start_btn, set_end_btn])
        self._draw_button(set_start_btn, mouse_pos)
        self._draw_button(set_end_btn, mouse_pos)

        self._draw_card(rx, 568, rw, 240, "Performance Analysis")
        perf = self.engine.performance
        obs = self.engine.obstacle_manager
        metrics = [
            ("Active Algorithm", perf.active_algorithm),
            ("Final Destination", f"{self.engine.end_point}"),
            ("Last Search Time", f"{perf.last_search_time_ms:.3f} ms"),
            ("Nodes Explored", f"{perf.last_nodes_explored} last / {perf.total_nodes_explored} total"),
            ("Planned Path Length", f"{perf.planned_path_length} steps"),
            ("Steps Executed", f"{perf.steps_taken} steps"),
            ("Total Movement Cost", f"{perf.total_movement_cost:.0f}"),
            ("Dynamic Obstacles", f"{obs.active_count} active ({obs.total_added} added)"),
            ("Battery Consumed", f"{robot.battery.total_consumed:.1f}%"),
            ("Route Recalculations", f"{obs.recalculations}"),
        ]
        tile_w = 234
        tile_h = 37
        for idx, (k, v) in enumerate(metrics):
            r_i = idx // 2
            c_i = idx % 2
            tx = rx + 12 + c_i * (tile_w + 10)
            ty = 598 + r_i * (tile_h + 4)
            trect = pygame.Rect(tx, ty, tile_w, tile_h)
            pygame.draw.rect(self.screen, COLORS["panel_bg"], trect, border_radius=6)
            pygame.draw.rect(self.screen, COLORS["card_border"], trect, width=1, border_radius=6)
            self.screen.blit(self.font_small.render(k, True, COLORS["text_muted"]), (tx + 8, ty + 2))
            self.screen.blit(self.font_heading.render(v, True, COLORS["text_primary"]), (tx + 8, ty + 16))

    def _render_comparison_modal(self, mouse_pos: Tuple[int, int]) -> None:
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 22, 210))
        self.screen.blit(overlay, (0, 0))

        mw, mh = 1040, 640
        mx = (WINDOW_WIDTH - mw) // 2
        my = (WINDOW_HEIGHT - mh) // 2
        self._draw_card(mx, my, mw, mh, "Algorithm Comparison Module (Live Warehouse Grid)")

        close_btn = UIButton(
            rect=pygame.Rect(mx + mw - 92, my + 10, 80, 28),
            label="Close",
            on_click=lambda: setattr(self, "show_comparison_modal", False),
            bg_color=(153, 27, 27),
        )
        self.modal_buttons.append(close_btn)
        self._draw_button(close_btn, mouse_pos)

        s, g = self.engine.comparison_pair
        sub = self.font_body.render(
            f"Same Start & Destination Test: Start = {s}  --->  Goal = {g}",
            True,
            COLORS["accent_cyan"],
        )
        self.screen.blit(sub, (mx + 16, my + 42))

        headers = ["Algorithm", "Found", "Path Length", "Total Path Cost", "Nodes Explored", "Execution Time (ms)"]
        col_xs = [mx + 20, mx + 190, mx + 310, mx + 460, mx + 640, mx + 820]
        hy = my + 76
        pygame.draw.rect(self.screen, COLORS["panel_bg"], (mx + 14, hy - 4, mw - 28, 30), border_radius=5)
        for htxt, hx in zip(headers, col_xs):
            self.screen.blit(self.font_heading.render(htxt, True, COLORS["accent_amber"]), (hx, hy))

        for idx, res in enumerate(self.engine.comparison_results):
            ry = hy + 36 + idx * 34
            if idx % 2 == 0:
                pygame.draw.rect(self.screen, (30, 39, 54), (mx + 14, ry - 4, mw - 28, 28), border_radius=4)
            row_vals = [
                res.algorithm,
                "Yes" if res.found else "No",
                f"{res.path_length} steps" if res.found else "-",
                f"{res.total_cost:.0f}" if res.found else "-",
                f"{res.nodes_explored}",
                f"{res.execution_time_ms:.4f} ms",
            ]
            for val, hx in zip(row_vals, col_xs):
                self.screen.blit(self.font_body.render(val, True, COLORS["text_primary"]), (hx, ry))

        ey = my + 260
        self.screen.blit(
            self.font_heading.render("Theoretical & Empirical Differences:", True, COLORS["accent_cyan"]),
            (mx + 18, ey),
        )
        ey += 28
        for title, body in self.engine.comparison_runner.get_explanations():
            self.screen.blit(self.font_heading.render(f"• {title}:", True, COLORS["accent_green"]), (mx + 20, ey))
            ey += 20
            words = body.split()
            line = ""
            for w in words:
                test = f"{line} {w}".strip()
                if len(test) > 125:
                    self.screen.blit(self.font_body.render(line, True, COLORS["text_primary"]), (mx + 34, ey))
                    ey += 18
                    line = w
                else:
                    line = test
            if line:
                self.screen.blit(self.font_body.render(line, True, COLORS["text_primary"]), (mx + 34, ey))
                ey += 24

    def _render_aostar_modal(self, mouse_pos: Tuple[int, int]) -> None:
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 22, 210))
        self.screen.blit(overlay, (0, 0))

        mw, mh = 1040, 640
        mx = (WINDOW_WIDTH - mw) // 2
        my = (WINDOW_HEIGHT - mh) // 2
        self._draw_card(mx, my, mw, mh, "AO* Task Planning — AND-OR Solution Graph & Alternatives")

        close_btn = UIButton(
            rect=pygame.Rect(mx + mw - 92, my + 10, 80, 28),
            label="Close",
            on_click=lambda: setattr(self, "show_aostar_modal", False),
            bg_color=(153, 27, 27),
        )
        self.modal_buttons.append(close_btn)
        self._draw_button(close_btn, mouse_pos)

        summary = self.engine.task_planner.last_summary
        if summary is None or not summary.found:
            msg = self.font_body.render(
                "No valid AO* plan available. Add reachable products to the order.",
                True,
                COLORS["accent_amber"],
            )
            self.screen.blit(msg, (mx + 20, my + 55))
            return

        info = (
            f"Selected Plan: {summary.selected_plan_label}   |   "
            f"Total Estimated Cost: {summary.total_estimated_cost:.1f}   |   "
            f"AO* Nodes Expanded: {summary.nodes_expanded}   |   "
            f"Time: {summary.execution_time_ms:.3f} ms"
        )
        self.screen.blit(self.font_body.render(info, True, COLORS["accent_cyan"]), (mx + 18, my + 42))

        self.screen.blit(
            self.font_heading.render("Alternative Plans Evaluated by AO*:", True, COLORS["accent_amber"]),
            (mx + 18, my + 74),
        )
        y_left = my + 100
        for label, cost, is_best in summary.alternative_plans[:12]:
            col = COLORS["accent_green"] if is_best else COLORS["text_primary"]
            prefix = "[SELECTED] " if is_best else "           "
            txt = f"{prefix}{label[:52]}  (cost={cost:.1f})"
            self.screen.blit(self.font_small.render(txt, True, col), (mx + 18, y_left))
            y_left += 20

        y_left += 12
        self.screen.blit(
            self.font_heading.render("Linearized Subtask Execution Plan:", True, COLORS["accent_cyan"]),
            (mx + 18, y_left),
        )
        y_left += 24
        for idx, step in enumerate(summary.steps[:11], start=1):
            stxt = f"{idx}. [{step.action}] {step.description}"
            self.screen.blit(self.font_small.render(stxt[:68], True, COLORS["text_primary"]), (mx + 20, y_left))
            y_left += 19

        rx_tree = mx + 520
        self.screen.blit(
            self.font_heading.render("Selected AND-OR Solution Subgraph:", True, COLORS["accent_purple"]),
            (rx_tree, my + 74),
        )
        y_right = my + 100
        for line in summary.solution_tree_lines[:24]:
            self.screen.blit(self.font_small.render(line[:72], True, COLORS["text_primary"]), (rx_tree, y_right))
            y_right += 20
