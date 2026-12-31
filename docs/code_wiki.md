# Code Wiki: Smart Rail System Blueprint (code_wiki.md)

---

## 1. Meta Information
* **Project Name:** Smart Rail (Multi-Train AI Scheduling & Conflict Resolution Simulator)
* **Version:** 3.0.0 (operator studies)
* **Last Updated:** 2026-12-31
* **Primary Author & Maintainer:** Kareem & Team

---

## 2. Technical Stack
* **Language:** Python 3.10+; optional `ortools`
* **GUI & Graphics Engine:** `PySide6` (Qt 6.6+)
* **Graph Modeling:** `networkx` (v3.0+)
* **Configuration & Serialization:** JSON schema with multi-layer fallback validation
* **Logging:** Centralized rotating file handler (`smart_rail.log`) and console streams
* **Architecture Pattern:** Decoupled Model-View-Controller (MVC) + Strategy Pattern for Solvers

---

## 3. Codebase Package Architecture

```
.
├── main.py              # Application entry point (the window)
├── algorithms/          # Pathfinders, schedulers, bookings and journey search
├── core/                # Network, physics, models, engine, replay, validator, map format
├── analysis/            # Delay studies, optimisers (heuristic and CP-SAT), validation
├── tools/               # Command-line programs: python -m tools.<name>
├── importers/           # OpenStreetMap, GTFS and railML import
├── generators/          # Random network generator
├── ui/                  # Qt window, map view, panels and timeline
├── data/                # config.json and maps/
├── tests/               # Unit, integration and randomised tests
└── docs/                # Guides, session reports, todo list, screenshots, archive
```

| Package | Modules |
| :--- | :--- |
| `algorithms/` | `base` (scheduler interface), `reservation` (bookings), `route_search` (whole-journey search), `first_fit`, `greedy`, `priority_edf`, `dynamic_reroute`, `bfs`, `dfs`, `dijkstra`, `floyd_warshall` |
| `core/` | `config_manager`, `logger`, `models`, `network`, `physics`, `scenario_format`, `scenario_manager`, `simulation_engine`, `execution` (replay with delays), `schedule_validator` |
| `analysis/` | `reports`, `optimiser` (booking order), `cpsat` and `cpsat_rules` (exact planner, needs OR-Tools), `calibration` (error against recorded arrivals) |
| `tools/` | `check_schedules`, `simulate`, `optimise`, `validate`, `import_map` |
| `importers/` | `osm`, `gtfs`, `railml`, `common` |
| `generators/` | `map_generator` |
| `ui/` | `main_window`, `controller`, `map_view`, `map_paint`, `train_panel`, `live_panel`, `timeline`, `theme`, `import_dialog`, `plan_dialog`, `fleet_dialog`, `i18n`, `arabic`, `dialogs` |
| `data/maps/` | `egypt`, `cairo_alexandria` (OpenStreetMap), `hub`, `london`, `empty` |

`scripts/` (function catalog, screenshots, PDF report) is kept locally and is not in the repository.

---

## 4. Algorithmic Strategies

| Algorithm | Type | Implementation File | Key Metric / Optimization |
| :--- | :--- | :--- | :--- |
| **BFS** | Pathfinding | [`algorithms/bfs.py`](../algorithms/bfs.py) | Unweighted shortest path (fewest station hops). |
| **DFS** | Pathfinding | [`algorithms/dfs.py`](../algorithms/dfs.py) | Deep path exploration / loop avoidance. |
| **Dijkstra** | Pathfinding | [`algorithms/dijkstra.py`](../algorithms/dijkstra.py) | Time-weighted travel duration minimization. |
| **Floyd-Warshall** | Pathfinding | [`algorithms/floyd_warshall.py`](../algorithms/floyd_warshall.py) | $O(1)$ all-pairs shortest paths query matrix. |
| **Greedy** | Deconfliction | [`algorithms/greedy.py`](../algorithms/greedy.py) | Incremental slot allocation with fixed-step backoff. |
| **First Fit** | Deconfliction | [`algorithms/first_fit.py`](../algorithms/first_fit.py) | First-come-first-served booking of the earliest feasible journey. |
| **Priority EDF** | Deconfliction | [`algorithms/priority_edf.py`](../algorithms/priority_edf.py) | Books higher-priority trains first. |
| **Dynamic Reroute** | Deconfliction | [`algorithms/dynamic_reroute.py`](../algorithms/dynamic_reroute.py) | K-shortest path load balancing around congested tracks. |

---

## 5. Data-Driven Architecture & Persistence
1. **`data/config.json`:** Controls all UI layout coordinates, simulation speed multipliers, colors, logging levels, and typography without hardcoded magic constants.
2. **`data/maps/*.json`:** Any `.json` file added to `data/maps/` is dynamically detected and selectable in the simulator UI.
3. **Custom Map Export:** **Save…** in the top bar saves the current canvas topology and train fleet directly to `data/maps/<name>.json`.

---

## 6. Error Handling & Logging Strategy
* **Logging:** Configured via [`core/logger.py`](../core/logger.py) with rotating file handler `smart_rail.log`.
* **Graceful Degradation:** Automatic default fallback on JSON parse failure, non-crashing handling of unselected train removal, safe integer coordinate validation, and informative GUI banner feedback.

---

## 7. Testing
`python -m pytest tests` runs the tests; `python tests/check_coverage.py` also requires every function and class to be exercised. Install `requirements-exact.txt` first, or the CP-SAT tests are skipped and that check fails. See the [operator guide](operator_guide.md) for the tools and limits.

## Service planner
`analysis/service_model.py` rates a set of lines for passengers, `analysis/lines.py` times them, `analysis/planner.py` searches, and `analysis/plan_check.py` books the result and measures it. `analysis/evolution.py` and `analysis/surrogate.py` are the evolutionary and learned-model searches, `analysis/variables.py` lists every adjustable number, and `ui/planner_panel.py` is the tab.
`analysis/parallel.py` runs several searches side by side. The experiments are written up in [reports/planner-experiments.md](reports/planner-experiments.md).
`analysis/tndp.py` and `tools/mandl.py` run the search on Mandl's benchmark; the data is fetched separately into `data/benchmarks/mandl`.
