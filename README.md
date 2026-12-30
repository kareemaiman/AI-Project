# Smart Rail: Multi-Train AI Scheduling & Conflict Resolution Simulator

[![Python 3.9+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Pygame](https://img.shields.io/badge/GUI-Pygame%20%26%20Pygame--GUI-green.svg)](https://www.pygame.org/)
[![NetworkX](https://img.shields.io/badge/Graph-NetworkX-orange.svg)](https://networkx.org/)
[![Architecture](https://img.shields.io/badge/Architecture-Data--Driven%20MVC-purple.svg)](#codebase-package-blueprint)

An interactive, multi-agent railway simulation, network topology designer, and AI-driven conflict resolution engine built with Python, Pygame, and NetworkX.

---

## 📸 Application in Action

| Egypt National Rail Simulation | 24-Hour Track Occupancy Gantt Chart |
| :---: | :---: |
| ![Egypt Simulation](docs/screenshots/egypt_simulation.png) | ![Gantt Chart](docs/screenshots/gantt_chart.png) |
| *Real-time fleet simulation with dynamic status indicators* | *Track occupancy over 24 hours* |

| Central Hub Benchmark (Live Stats) | Procedural Random Map Generator |
| :---: | :---: |
| ![Hub Network](docs/screenshots/hub_network.png) | ![Random Map](docs/screenshots/random_map.png) |
| *Hub topology and live statistics* | *Procedural Prim's MST network with generated fleet* |

---

## 🚆 Overview

**Smart Rail** is an offline railway planning simulator. It schedules trains over a network of single and multiple track, books each train's whole journey before it moves so trains cannot collide or deadlock, and measures how a timetable copes with delays. It has **not** been validated against real running, and it must not be used for live dispatching or signalling.

---

## ✨ Key Features

- **Infrastructure and timetables:** parallel tracks, signal blocks, junctions, sidings, platform and train lengths, closures, booked times, connections and turnarounds.
- **Operator studies:** randomised days, scenario comparison, booking-order optimisation, comparison with recorded arrivals, and import from OpenStreetMap, GTFS and railML files. See the [operator guide](docs/operator_guide.md), including what is **not** yet validated.
- **Station Capacity & Deadlock Avoidance:**
  - Each station holds a limited number of trains: `default_platforms` in [`data/config.json`](data/config.json), or a per-station `"platforms"` value in a map file.
  - A train books its whole journey, track and platforms, before it moves, so it can never get stuck holding a platform. Before departing and after arriving it is off the network.
  - Trains are booked one at a time and earlier bookings are never moved, so waits are not optimal.
- **Real Units:**
  - Time is counted in seconds and every track has a length and a speed limit. Run time is length divided by the lower of the track limit and the train's top speed. Trains accelerate and brake, gradients change both, and a train may pass a station without stopping.
  - In map files, a track is either `["A", "B"]` or `{"from": "A", "to": "B", "length_km": 208, "speed_kmh": 120}`. Trains take `"start_delay_min"` and an optional `"max_speed_kmh"`.
  - Tracks without a length use the drawing distance times the map's `"km_per_unit"` (default 1.0), and tracks without a limit use `default_speed_kmh`. **Except for Cairo - Alexandria, the shipped maps have no real lengths, so their timings are placeholders.**
- **Data-Driven Architecture:**
  - **Zero Hardcoded Values:** All colors, layout dimensions, simulation speed multipliers, safety headways, and typography reside in [`data/config.json`](data/config.json).
  - **JSON Map Engine:** All maps are stored in `data/maps/*.json`. Dropping any new JSON map into the directory instantly makes it available in the simulator.
  - **Custom Map Exporter:** Author custom stations and tracks in the visual editor and save them directly to a JSON map file from the UI.
- **Dedicated Algorithmic Suite (Individual Modular Solvers):**
  - **Pathfinding:**
    - `BFS`: Unweighted minimum-hop routing ([`algorithms/bfs.py`](algorithms/bfs.py)).
    - `DFS`: Deep path exploration ([`algorithms/dfs.py`](algorithms/dfs.py)).
    - `Dijkstra`: Time-weighted optimal shortest paths ([`algorithms/dijkstra.py`](algorithms/dijkstra.py)).
    - `Floyd-Warshall`: All-pairs shortest paths query matrix ([`algorithms/floyd_warshall.py`](algorithms/floyd_warshall.py)).
  - **Deconfliction & Scheduling:**
    - `First Fit`: First-come-first-served booking of the earliest feasible journey ([`algorithms/first_fit.py`](algorithms/first_fit.py)).
    - `Greedy`: Incremental earliest-available reservation with step backoff ([`algorithms/greedy.py`](algorithms/greedy.py)).
    - `Priority EDF`: Books express, then standard, then freight trains, with a shorter headway for express ([`algorithms/priority_edf.py`](algorithms/priority_edf.py)).
    - `Dynamic Reroute`: K-shortest paths alternative corridor load-balancing ([`algorithms/dynamic_reroute.py`](algorithms/dynamic_reroute.py)).
- **Procedural Random Map Generator:**
  - Generates guaranteed-connected railway graphs using Prim's MST with alternative cross-tracks and procedural multi-stop train fleets with assigned priorities (`1=Express`, `2=Standard`, `3=Freight`).
- **24-Hour Gantt Chart (Track Usage Table):**
  - High-performance cached visualization of track occupancy across a 24-hour cycle (`86400` simulation seconds) with day-boundary wrapping.
- **Structured Logging & Graceful Error Recovery:**
  - Rotating file logger (`smart_rail.log`) capturing system events, exceptions, and diagnostics.
  - Automatic fallback defaults on corrupted JSON files without crashing.

---

## 🏛️ Project Layout

```
.
├── main.py              # Application entry point (the window)
├── algorithms/          # Pathfinders, schedulers, bookings and journey search
├── core/                # Network, physics, models, engine, replay, validator, map format
├── analysis/            # Delay studies, optimisers (heuristic and CP-SAT), validation
├── tools/               # Command-line programs: python -m tools.<name>
├── importers/           # OpenStreetMap, GTFS and railML import
├── generators/          # Random network generator
├── ui/                  # Pygame widgets, drawing and mouse handling
├── data/                # config.json and maps/
├── tests/               # Unit, integration and randomised tests
└── docs/                # Guides, session reports, todo list, screenshots, archive
```

Details are in the [code wiki](docs/code_wiki.md).

---

## 🚀 Quickstart & Installation

### 1. Prerequisites
- Python 3.10 or higher.

### 2. Setup Environment
```bash
git clone https://github.com/kareemaiman/AI-Project.git
cd AI-Project

# Install dependencies
pip install -r requirements.txt
```

### 3. Launch Simulator
```bash
python main.py
```

### 4. Run Test Suite
```bash
pip install pytest coverage
pip install -r requirements-exact.txt   # optional: exact CP-SAT planner
python -m pytest tests
python tests/check_coverage.py   # also proves every function and class is exercised
```

### 5. Check Schedules
Plans every map with every algorithm and re-checks the result with an independent validator:
```bash
python -m tools.check_schedules --days 7
```

---

## 🎮 Controls & User Guide

| Action | Control / Interaction |
| :--- | :--- |
| **Pan Map** | Left-Click and Drag on map canvas |
| **Zoom In / Out** | `+` and `-` buttons on bottom-left |
| **Select / Link Stations** | Left-Click first station, then Left-Click second station |
| **Delete Station / Track** | Right-Click directly on a station node or track line |
| **Add Station** | Enter Name, X, Y in **CONFIG** tab and press <kbd>Enter</kbd> |
| **Cycle Maps** | Click **MAP** button in **CONFIG** tab to cycle JSON scenarios |
| **Generate Random Map** | Click **GENERATE RANDOM MAP** in **CONFIG** tab |
| **Save Custom Map** | Click **SAVE MAP JSON** in **CONFIG** tab |
| **Choose Algorithm** | Use the dropdown in the **CONFIG** tab (`FIRST_FIT`, `GREEDY`, `PRIORITY_EDF`, `DYNAMIC_REROUTE`) |
| **Add / Update Train** | Configure ID, Color, Start Delay (minutes), Priority (1-3), and comma-separated Stops in **SCHED** tab, then click **ADD / UPDATE TRAIN** |
| **Start / Stop Simulation** | Click **START SIMULATION** / **STOP SIMULATION** |
| **Scroll Gantt Chart** | Mouse Wheel Up/Down while **TABLE** tab is active |

---

## 📚 Documentation

| Document | Contents |
| :--- | :--- |
| [Operator guide](docs/operator_guide.md) | Command-line tools, map format, delay model, limits |
| [Code wiki](docs/code_wiki.md) | Architecture and every module |
| [Project plan](docs/project_plan.md) | Goals, scope and status |
| [Todo list](docs/TODO.md) | Next work |
| [Session reports](docs/reports/) | What changed and how it was checked |
| [Function catalog](docs/functions.md) | Generated list of classes and functions |
| [Development rules](docs/dev_rules.md) | Standards for changes |
| [Manual tests](docs/manual_tests.csv) | Checks to run by hand in the window |
| [Archived report](docs/archive/Smart_Rail_Technical_Report.pdf) | Version 2.0 report; **out of date** |

---

## 📄 License
`data/maps/cairo_alexandria.json` contains OpenStreetMap data, © OpenStreetMap contributors, under the ODbL.

Intended to be MIT-licensed; a `LICENSE` file has not been added yet.
