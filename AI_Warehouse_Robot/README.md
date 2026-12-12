# AI Warehouse Robot: Task Planning & Pathfinding

A Python and Pygame 2D robotics simulation demonstrating classical Artificial Intelligence search and planning algorithms in an automated warehouse environment.

## 1. Problem Statement
Automated fulfillment centers must plan *what* sequence of picking tasks to execute for multi-item customer orders and *how* to navigate warehouse aisles safely while avoiding walls, minimizing travel through high-traffic zones, adapting to unexpected obstacles, and managing battery reserves.

## 2. Project Objectives
- Model a 2D warehouse grid with shelves, walls, high-traffic aisles, charging stations, and a packing station.
- Implement **AO\***, **BFS**, **UCS**, **A\***, and **Greedy Best-First Search** from scratch using standard Python data structures (`list`, `dict`, `deque`, `heapq`).
- Simulate smooth robot navigation with live explored-node and final-path visualization.
- Allow users to interactively configure the **Starting Point** (Green `S`) and **Ending Point** (Red `E`) on any valid open cell.
- Implement proactive battery estimation, automatic recharging interruption, and seamless task resumption.
- Support dynamic obstacles with lookahead collision avoidance and automatic route recalculation.

## 3. Installation & Running
```bash
cd AI_Warehouse_Robot
pip install -r requirements.txt
python main.py
```

## 4. Testing Instructions
```bash
python -m unittest discover -s tests -v
```
