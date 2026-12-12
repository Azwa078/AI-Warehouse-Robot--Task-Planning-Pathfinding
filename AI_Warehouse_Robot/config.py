"""
config.py
Central configuration for the AI Warehouse Robot simulation.
Contains window dimensions, color palette, grid symbols, costs,
battery thresholds, product catalog, and the default warehouse layout.
"""

# Window & Loop Settings
WINDOW_WIDTH = 1360
WINDOW_HEIGHT = 820
FPS = 60
WINDOW_TITLE = "AI Warehouse Robot: Task Planning & Pathfinding"

# Grid Layout Settings (Left Panel)
GRID_ROWS = 12
GRID_COLS = 16
CELL_SIZE = 50
GRID_ORIGIN_X = 20
GRID_ORIGIN_Y = 68

# Right Dashboard Layout
RIGHT_PANEL_X = 838
RIGHT_PANEL_WIDTH = 502

# Cell Symbols
CELL_OPEN = "0"
CELL_WALL = "1"
CELL_HIGH_TRAFFIC = "5"
CELL_ROBOT_START = "R"
CELL_SHELF = "S"
CELL_CHARGER = "C"
CELL_PACKING = "P"
CELL_DYNAMIC_OBSTACLE = "D"

# Movement Costs (Admissible heuristic uses MIN_MOVE_COST)
COST_NORMAL = 1
COST_HIGH_TRAFFIC = 5
MIN_MOVE_COST = 1

# Battery Management Settings
INITIAL_BATTERY = 100.0
LOW_BATTERY_THRESHOLD = 20.0
SAFETY_RESERVE = 15.0
BATTERY_DRAIN_NORMAL = 1.5
BATTERY_DRAIN_HIGH_TRAFFIC = 3.5
RECHARGE_RATE_PER_TICK = 1.8

# Robot Animation Speed (pixels per second)
ROBOT_SPEED_PX = 230.0

# Supported Algorithms
PATHFINDING_ALGORITHMS = ["BFS", "UCS", "A*", "Greedy"]
ALL_ALGORITHMS = ["AO*", "BFS", "UCS", "A*", "Greedy"]

# Product Catalog mapped to Shelf Coordinates (row, col)
PRODUCT_SHELVES = {
    "Laptop": [(3, 2), (3, 11)],
    "Book": [(7, 2), (7, 10)],
    "Phone": [(10, 3)],
    "Headphones": [(5, 13)],
    "Tablet": [(9, 13)],
}

PRODUCT_SHORT_CODES = {
    "Laptop": "LAP",
    "Book": "BOK",
    "Phone": "PHN",
    "Headphones": "HDP",
    "Tablet": "TAB",
}

# Default 12 x 16 Warehouse Grid
DEFAULT_WAREHOUSE_GRID = [
    ["1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1"],
    ["1", "R", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "C", "1"],
    ["1", "0", "1", "1", "0", "1", "1", "0", "1", "1", "0", "1", "1", "0", "0", "1"],
    ["1", "0", "S", "0", "0", "5", "5", "5", "5", "0", "0", "S", "0", "0", "0", "1"],
    ["1", "0", "1", "1", "0", "5", "1", "1", "5", "0", "1", "1", "0", "1", "0", "1"],
    ["1", "0", "0", "0", "0", "5", "0", "0", "5", "0", "0", "0", "0", "S", "0", "1"],
    ["1", "0", "1", "1", "0", "5", "1", "1", "5", "0", "1", "1", "0", "1", "0", "1"],
    ["1", "0", "S", "0", "0", "5", "5", "5", "5", "0", "S", "0", "0", "0", "0", "1"],
    ["1", "0", "1", "1", "0", "0", "0", "0", "0", "0", "1", "1", "0", "1", "0", "1"],
    ["1", "C", "0", "0", "0", "1", "1", "0", "1", "1", "0", "0", "0", "S", "0", "1"],
    ["1", "0", "0", "S", "0", "0", "0", "P", "0", "0", "0", "0", "0", "0", "0", "1"],
    ["1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1", "1"],
]

# UI Color Palette
COLORS = {
    "bg": (18, 24, 34),
    "panel_bg": (28, 36, 50),
    "card_bg": (36, 46, 63),
    "card_border": (58, 72, 96),
    "text_primary": (238, 242, 248),
    "text_muted": (154, 168, 190),
    "accent_blue": (59, 130, 246),
    "accent_blue_hover": (85, 150, 255),
    "accent_green": (34, 197, 94),
    "accent_amber": (245, 158, 11),
    "accent_red": (239, 68, 68),
    "accent_purple": (168, 85, 247),
    "accent_cyan": (6, 182, 212),
    "button_bg": (48, 61, 84),
    "button_hover": (65, 82, 112),
    "button_active": (37, 99, 235),
    "button_disabled": (38, 46, 58),
    # Grid Cell Colors
    "cell_open": (226, 232, 240),
    "cell_wall": (45, 55, 72),
    "cell_high_traffic": (253, 186, 116),
    "cell_start": (147, 197, 253),
    "cell_shelf": (196, 181, 253),
    "cell_charger": (134, 239, 172),
    "cell_packing": (253, 224, 71),
    "cell_dynamic": (220, 38, 38),
    "grid_line": (148, 163, 184),
    "explored_overlay": (56, 189, 248, 115),
    "path_line": (234, 88, 12),
    "path_node": (249, 115, 22),
    "robot_body": (30, 64, 175),
    "robot_ring": (96, 165, 250),
}
