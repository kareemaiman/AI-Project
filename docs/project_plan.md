# Smart Rail: Multi-Train AI Scheduling & Conflict Resolution Simulator

## 1. Project Overview & Goal
**Smart Rail** is an offline planning simulator for what-if questions on a railway, such as adding trains or a passing loop. It schedules trains without collisions or deadlocks and reports how the plan copes with delays. Live dispatching and signalling are out of scope, because they need formal safety certification.

**Status:** the scheduling, study and import features are built and tested. Nothing has been validated against real running. See [TODO.md](TODO.md).

---

## 2. Scope & Capabilities

### A. Network and Pathfinding
- Stations with platforms, lengths and sidings; junctions; single or parallel tracks with direction, signal blocks, speed limits, gradients and closures.
- Trains with top speed, acceleration, braking, length, timetables, connections and turnarounds.
- Pathfinding: **BFS**, **DFS**, **Dijkstra** and **Floyd-Warshall**.

### B. Scheduling and Studies
- **Whole-journey booking:** track and station space are reserved before a train moves.
- **Solvers:** First Fit, Greedy, Priority EDF and Dynamic Reroute.
- **Optimisers:** a booking-order heuristic, and an optional OR-Tools CP-SAT planner.
- **Studies:** replay under random delays, punctuality and capacity reports, comparison with recorded arrivals.
- **Independent validator:** checks every schedule without sharing the schedulers' logic.
- **Import:** OpenStreetMap, GTFS and railML files.

### C. Data-Driven Architecture & Persistence
- **Zero Hardcoded Constants:** All colors, window dimensions, simulation physics, headway margins, and typography defined in `data/config.json`.
- **JSON Map System:** All topologies stored in `data/maps/*.json`.
- **Map Authoring & Export:** Live station placing, track linking, and instant JSON map saving from the UI.
- **Procedural Network Generator:** Generates connected random railway graphs using Prim's MST with random cross-links and random train fleets.

---

## 3. High-Level System Architecture

```mermaid
graph TD
    CFG[data/config.json] --> CM[ConfigManager]
    MAP[data/maps/*.json] --> SM[ScenarioManager]
    FILES[OSM / GTFS / railML] --> IMP[importers] --> MAP
    CM --> APP[main.py window]
    SM --> APP
    CM --> TOOLS[tools: command line]
    SM --> TOOLS
    APP --> SE[SimulationEngine]
    TOOLS --> SE
    TOOLS --> AN[analysis: delays, optimisers, validation]
    AN --> SE
    SE --> SCH[algorithms: schedulers]
    SCH --> NET[core: network and physics]
    SE --> VAL[core: independent validator]
```
