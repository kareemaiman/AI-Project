# Smart Rail: Automated API & Function Directory (`functions.md`)

> **Generated on:** 2026-12-31 01:02:01  
> **Note:** Do not manually edit this file. It is automatically compiled by `scripts/parse_functions.py`.

---

## Module: [`algorithms/__init__.py`](../algorithms/__init__.py)
**Description:** Smart Rail Algorithms Package.

Hosts individual pathfinding and scheduling deconfliction algorithms:
BFS, DFS, Dijkstra, Floyd-Warshall, Greedy, First Fit, Priority EDF, and Dynamic Reroute.

---

## Module: [`algorithms/base.py`](../algorithms/base.py)
**Description:** Smart Rail Base Scheduler.

The abstract interface shared by all deconfliction solvers, and the booking of a
whole journey into the reservation table.

### Classes

#### `class BaseScheduler` (Line 20)
Abstract base class for all multi-train scheduling and deconfliction algorithms.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph: RailwayGraph, safety_margin: float)` | Initializes scheduler with reference graph model and reservation table. |
| `_load_closures` | `_load_closures(self) -> None` | Books the network's planned closures into the table. |
| `reset` | `reset(self) -> None` | Clears all bookings and cached routes, keeping planned closures. |
| `cleanup_old_reservations` | `cleanup_old_reservations(self, current_time: int) -> None` | Purges expired reservations from table. |
| `min_headway` | `min_headway(self) -> float` | Smallest gap this solver intends to leave between trains. |
| `preference` | `preference(self, configs: List[RouteConfig]) -> List[RouteConfig]` | Which trains should book first. Defaults to first-come-first-served. |
| `planning_order` | `planning_order(self, configs: List[RouteConfig]) -> List[RouteConfig]` | The solver's preference, adjusted so feeder trains are booked before connections. |
| `max_speed` | `max_speed(self, train_id: int) -> Optional[float]` | Top speed of a train, or None if only the tracks limit it. |
| `resolve_paths` | `resolve_paths(self, stops: List[str], train_id: Optional[int]) -> List[List[str]]` | Finds the shortest path for every leg before anything is booked. |
| `call_requirements` | `call_requirements(self, train_id: int, stops: List[str]) -> Optional[List[Call]]` | Dwell and earliest departure at each stop, from timetable and connections. |
| `book_journey` | `book_journey(self, train_id: int, stops: List[str], legs: List[List[List[str]]], color: Tuple[int, int, int], start_time: int, step: int, margin: float) -> Tuple[List[ScheduleEvent], int, float]` | Searches for the whole journey first, then books its track and station space. |
| `_book` | `_book(self, train_id: int, events: List[ScheduleEvent], calls: List[Call]) -> None` | Records a found journey in the reservation table. |
| `_run_times` | `_run_times(self, train_id: int)` | Returns this train's cached section run-time function. |
| `schedule_route` | `schedule_route(self, train_id: int, stops: List[str], color: Tuple[int, int, int], start_time: int, priority: int) -> Tuple[List[ScheduleEvent], int, float]` | Schedules a full multi-stop train route. |

---

## Module: [`algorithms/bfs.py`](../algorithms/bfs.py)
**Description:** Breadth-First Search (BFS) Pathfinding Algorithm.

Finds the route between two stations with the fewest intermediate station hops.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `bfs_path` | `bfs_path(graph: RailwayGraph, start: str, end: str) -> List[str]` | Computes unweighted shortest path (fewest station hops) using Breadth-First Search. |

---

## Module: [`algorithms/dfs.py`](../algorithms/dfs.py)
**Description:** Depth-First Search (DFS) Pathfinding Algorithm.

Explores paths deeply to discover alternative loop-free routes between stations.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `dfs_path` | `dfs_path(graph: RailwayGraph, start: str, end: str) -> List[str]` | Computes a path between two stations using Depth-First Search exploration. |

---

## Module: [`algorithms/dijkstra.py`](../algorithms/dijkstra.py)
**Description:** Dijkstra Shortest Path Algorithm.

Computes the time-optimal path between stations weighted by track travel durations.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `dijkstra_path` | `dijkstra_path(graph: RailwayGraph, start: str, end: str, max_speed_kmh: Optional[float]) -> List[str]` | Computes time-optimal shortest path using Dijkstra's priority queue algorithm. |

---

## Module: [`algorithms/dynamic_reroute.py`](../algorithms/dynamic_reroute.py)
**Description:** Dynamic Re-routing & Multi-Path Deconfliction Algorithm.

Explores alternative physical track corridors when primary shortest-path tracks
experience severe congestion, dynamically load-balancing the railway network.

### Classes

#### `class DynamicRerouteScheduler` (Line 15)
Dynamic multi-path scheduler exploring k-shortest alternative track routes.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph: RailwayGraph, safety_margin: float, k_paths: int)` | Initializes dynamic reroute scheduler. |
| `_get_k_shortest_paths` | `_get_k_shortest_paths(self, start: str, end: str, speed) -> List[List[str]]` | Returns up to k shortest distinct physical paths between start and end. |
| `schedule_route` | `schedule_route(self, train_id: int, stops: List[str], color: Tuple[int, int, int], start_time: int, priority: int) -> Tuple[List[ScheduleEvent], int, float]` | Searches all candidate paths together and books the earliest arrival. |

---

## Module: [`algorithms/first_fit.py`](../algorithms/first_fit.py)
**Description:** First-Fit Deconfliction Algorithm.

Books each train, in list order, on the earliest journey that fits around the trains
already booked, retrying departures in one-minute steps. It does not move earlier
trains; see analysis/optimiser.py for a search that changes the booking order.

### Classes

#### `class FirstFitScheduler` (Line 14)
First-come-first-served booking of the earliest feasible journey.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph: RailwayGraph, safety_margin: float)` | Initializes the solver with its headway. |
| `schedule_route` | `schedule_route(self, train_id: int, stops: List[str], color: Tuple[int, int, int], start_time: int, priority: int) -> Tuple[List[ScheduleEvent], int, float]` | Books the first journey satisfying all spacing and platform constraints. |

---

## Module: [`algorithms/floyd_warshall.py`](../algorithms/floyd_warshall.py)
**Description:** Floyd-Warshall All-Pairs Shortest Path Algorithm.

Computes the all-pairs distance matrix and intermediate predecessor matrix
for instant O(1) routing across the entire railway graph.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `floyd_warshall_all_pairs` | `floyd_warshall_all_pairs(graph: RailwayGraph) -> Tuple[Dict[Tuple[str, str], float], Dict[Tuple[str, str], Optional[str]]]` | Computes all-pairs shortest paths using the dynamic programming Floyd-Warshall algorithm. |
| `reconstruct_floyd_path` | `reconstruct_floyd_path(next_node: Dict[Tuple[str, str], Optional[str]], start: str, end: str) -> List[str]` | Reconstructs shortest path from Floyd-Warshall next-hop table. |

---

## Module: [`algorithms/greedy.py`](../algorithms/greedy.py)
**Description:** Greedy Earliest-Deadline Scheduling Algorithm.

Assigns earliest possible track reservations per leg, pushing departure forward
iteratively by fixed-step delays upon detecting contention.

### Classes

#### `class GreedyScheduler` (Line 13)
Greedy incremental reservation deconfliction algorithm.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph: RailwayGraph, safety_margin: float, step_delay: int)` | Initializes Greedy scheduler with configurable backoff step. |
| `schedule_route` | `schedule_route(self, train_id: int, stops: List[str], color: Tuple[int, int, int], start_time: int, priority: int) -> Tuple[List[ScheduleEvent], int, float]` | Books the earliest journey, retrying departures in coarse steps. |

---

## Module: [`algorithms/priority_edf.py`](../algorithms/priority_edf.py)
**Description:** Priority Earliest Deadline First (Priority EDF) Deconfliction Algorithm.

Schedules trains based on service tier (1=Express, 2=Standard, 3=Freight).
Higher priority tiers book track first and are allocated tighter headway windows and smaller backoff steps.

### Classes

#### `class PriorityEDFScheduler` (Line 13)
Tier-aware priority scheduler minimizing high-priority passenger train delays.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph: RailwayGraph, safety_margin: float)` | Initializes Priority EDF solver. |
| `min_headway` | `min_headway(self) -> float` | Express trains may follow slightly closer than the standard safety margin. |
| `preference` | `preference(self, configs: List[RouteConfig]) -> List[RouteConfig]` | Orders trains by service tier, then by earliest departure. |
| `schedule_route` | `schedule_route(self, train_id: int, stops: List[str], color: Tuple[int, int, int], start_time: int, priority: int) -> Tuple[List[ScheduleEvent], int, float]` | Schedules train route with tier-adjusted search step and safety buffers. |

---

## Module: [`algorithms/reservation.py`](../algorithms/reservation.py)
**Description:** Smart Rail Reservation Table.

Records which running lines and station tracks are booked, and when. Times are
seconds and every interval is half-open.

### Classes

#### `class ReservationTable` (Line 15)
Bookings of running lines and station tracks, plus planned closures.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, safety_margin: float)` | Initializes an empty table with the required headway. |
| `reset` | `reset(self) -> None` | Clears every booking and closure. |
| `close` | `close(self, key: object, start: float, end: float) -> None` | Closes a section (frozenset of its ends) or a station (its name). |
| `get_edge_key` | `get_edge_key(self, u: str, v: str, line: int) -> Tuple[str, str, int]` | Canonical key of one running line of a section. |
| `reserve` | `reserve(self, u: str, v: str, start: float, end: float, train_id: int, line: int) -> None` | Books a run from u to v. |
| `earliest_clear` | `earliest_clear(self, u: str, v: str, start: float, duration: float, margin: float, line: int, blocks: int) -> float` | Returns start if a run from u to v may begin then, else a later time to retry. |
| `check_conflict` | `check_conflict(self, u: str, v: str, start: float, end: float, margin: float, line: int, blocks: int) -> bool` | True if a run from u to v during [start, end] is not allowed. |
| `occupy` | `occupy(self, station: str, start: float, end: float, track: int) -> None` | Books one station track during [start, end). |
| `free_windows` | `free_windows(self, station: str, track: int) -> List[Tuple[float, float]]` | Time windows in which a station track is free. |
| `cleanup_old` | `cleanup_old(self, current_time: int) -> None` | Forgets bookings that can no longer affect anything. |

---

## Module: [`algorithms/route_search.py`](../algorithms/route_search.py)
**Description:** Smart Rail Whole-Journey Space-Time Search.

Finds the earliest arrival for a multi-stop route under line spacing, station track,
train length, booked-departure and closure constraints. The whole journey is found
before anything is booked, so a train never holds a track with nowhere to go.

A train either stops at the end of a hop, spending time braking and later
accelerating, or passes through at speed and must take the next hop at once. A hop
runs from one station to the next, straight through any junctions on the way.

### Classes

#### `class Move` (Line 20)
One section of a found journey.

#### `class Call` (Line 31)
Requirements at the origin or at one requested stop.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `split_into_hops` | `split_into_hops(path: List[str], junctions) -> List[Tuple[str, ...]]` | Cuts a station path into station-to-station hops running through junctions. |
| `time_to_go` | `time_to_go(links, goals, calls, hop_cost) -> List[Dict[str, float]]` | Lower bound, per leg and station, on the seconds still needed to finish. |
| `search_journey` | `search_journey(table, graph, legs: List[List[List[str]]], start_time: int, step: int, margin: float, calls: List[Call], train_length: float, default_platforms: int, run_time: Callable[[str, str, bool, bool], int]) -> Tuple[List[Move], int]` | Earliest-arrival A* search over (leg, station, free window on a station track). |

---

## Module: [`analysis/__init__.py`](../analysis/__init__.py)
**Description:** Smart Rail Analysis: delay studies, booking-order and exact optimisation, validation.

---

## Module: [`analysis/calibration.py`](../analysis/calibration.py)
**Description:** Smart Rail Validation Against Observed Running.

Compares simulated arrival times with recorded ones. A small error on a real line is
the evidence needed before trusting what-if results; this module measures it, it
does not supply the data.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `parse_clock` | `parse_clock(text: str) -> int` | Seconds after midnight from HH:MM or HH:MM:SS. |
| `read_observed` | `read_observed(path: str) -> List[dict]` | Reads a CSV with columns train_id, station and arrival. |
| `compare` | `compare(events: List[ScheduleEvent], observed: List[dict], tolerance: int) -> Dict` | Matches each recorded arrival to the train's first simulated arrival there. |

---

## Module: [`analysis/cpsat.py`](../analysis/cpsat.py)
**Description:** Smart Rail Exact Planner (OR-Tools CP-SAT).

Chooses every departure, stop, running line and station track at once, minimising the
same priority-weighted journey time as analysis/optimiser.py, with first-fit as the
baseline and starting point.

What "optimal" means here: best for this model, which plans one trip per train over
the shortest path for each leg. It does not choose other routes or return trips.
Needs the optional ortools package (requirements-exact.txt).

### Classes

#### `class ExactResult` (Line 27)
Outcome of an exact solve. Costs are weighted seconds.

#### `class Section` (Line 37)
Variables of one train on one section.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `_train_model` | `_train_model(model, scheduler, cfg: RouteConfig, horizon: int)` | Creates one train's movements; returns (sections, station stays). |
| `_connections` | `_connections(model, trains, plans) -> None` | A connecting train leaves after its feeder has arrived. |
| `_hint` | `_hint(model, plans, events) -> None` | Starts the search from the baseline plan. |
| `solve_exact` | `solve_exact(graph: RailwayGraph, trains: Dict[int, RouteConfig], cfg: ConfigManager, seconds: float, workers: int) -> ExactResult` | Plans one trip of every train with CP-SAT. |

---

## Module: [`analysis/cpsat_rules.py`](../analysis/cpsat_rules.py)
**Description:** Smart Rail CP-SAT Safety Rules.

Line spacing, signalling blocks, closures and station tracks for analysis/cpsat.py. They
restate the rules in core/schedule_validator.py, which checks every solution.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `_ceil_div` | `_ceil_div(model, value, divisor: int, horizon: int, name: str)` | A variable equal to ceil(value / divisor). |
| `add_line_rules` | `add_line_rules(model, graph, sections: list, headway: int, horizon: int) -> None` | Spaces different trains on the same running line and respects closures. |
| `add_station_rules` | `add_station_rules(model, graph, stays: List[tuple], horizon: int) -> None` | One train at a time on each station track, and none while the station is closed. |

---

## Module: [`analysis/optimiser.py`](../analysis/optimiser.py)
**Description:** Smart Rail Booking-Order Optimiser.

Trains are booked one at a time, so the order decides who waits. This searches over
orders to reduce priority-weighted journey time. It starts from the orders the
standard solvers use, which are the baselines it has to beat, then tries moving one
train at a time. It is a heuristic: it does not prove an order is optimal.

### Classes

#### `class OptimisationResult` (Line 22)
Best order found and how it compares with the baselines.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `plan_in_order` | `plan_in_order(graph, trains, order, cfg, algorithm)` | Plans the day booking trains in the given order; returns (cost, events). |
| `journey_cost` | `journey_cost(trains: Dict[int, RouteConfig], events: List[ScheduleEvent]) -> float` | Priority-weighted seconds from each train's wanted start to the end of its first trip. |
| `optimise_order` | `optimise_order(graph: RailwayGraph, trains: Dict[int, RouteConfig], cfg: ConfigManager, iterations: int, seed: int, algorithm: str) -> OptimisationResult` | Searches for a booking order with lower cost. |

---

## Module: [`analysis/reports.py`](../analysis/reports.py)
**Description:** Smart Rail Operator Reports.

Runs a planned timetable through many randomised days and summarises punctuality,
knock-on delay and capacity use.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `plan_day` | `plan_day(graph: RailwayGraph, trains: Dict[int, RouteConfig], algorithm: str, cfg: ConfigManager)` | Plans one day and returns (engine, movements). |
| `random_disruption` | `random_disruption(events: List[ScheduleEvent], rng: random.Random, settings: dict) -> Disruption` | Draws one day's delays. |
| `arrival_delays` | `arrival_delays(trains: Dict[int, RouteConfig], events: List[ScheduleEvent], outcome: Outcome) -> Dict[int, List[int]]` | Lateness at each requested stop, per train, against booked or planned arrival. |
| `capacity_use` | `capacity_use(graph: RailwayGraph, events: List[ScheduleEvent], window: int) -> Dict[str, float]` | Share of the window each section's lines are occupied, from 0 to 1. |
| `summarise` | `summarise(delays: List[int], punctual_within: int) -> Dict[str, float]` | Mean, 95th percentile, worst and share on time of a set of delays in seconds. |
| `run_scenario` | `run_scenario(graph: RailwayGraph, trains: Dict[int, RouteConfig], algorithm: str, cfg: ConfigManager, runs: int, seed: int, closures: List[tuple]) -> dict` | Plans once, then simulates many randomised days. |

---

## Module: [`core/__init__.py`](../core/__init__.py)
**Description:** Smart Rail Core Package.

---

## Module: [`core/config_manager.py`](../core/config_manager.py)
**Description:** Smart Rail Configuration Manager & Schema Validator.

Loads data-driven configuration from data/config.json with comprehensive validation,
fallback default recovery, and runtime config access.

### Classes

#### `class ConfigManager` (Line 100)
Manages reading, caching, and validating data/config.json.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, config_path: str)` | Initializes configuration loader with target path. |
| `load` | `load(self) -> Dict[str, Any]` | Loads configuration from JSON file. If missing or corrupted, |
| `save_defaults` | `save_defaults(self) -> None` | Writes the default configuration to the JSON file path. |
| `_validate_and_merge` | `_validate_and_merge(self, loaded: Dict[str, Any]) -> Dict[str, Any]` | Ensures all required nested keys exist, filling missing keys from fallback. |
| `get` | `get(self, section: str, key: str, default: Any) -> Any` | Retrieves a configuration value safely. |
| `get_color` | `get_color(self, name: str) -> Tuple[int, int, int]` | Returns an RGB color tuple by key name. |
| `get_preset_train_colors` | `get_preset_train_colors(self) -> List[Tuple[int, int, int]]` | Returns list of preset RGB train colors. |

---

## Module: [`core/execution.py`](../core/execution.py)
**Description:** Smart Rail Event-Driven Execution of a Planned Day.

Replays a plan with disruption applied. Trains keep the planned order on every line
and station track, so a late train holds back the ones behind it (knock-on delay).
Each departure and arrival is an event; an event moving later wakes only the events
that depend on it.

### Classes

#### `class Disruption` (Line 20)
What goes wrong on one day. All times are seconds.

#### `class Outcome` (Line 29)
What actually happened.

#### `class _Constraints` (Line 84)
Builds and solves the "not before" relations between departures and arrivals.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph, trains, events, disruption, headway, dwell, allowance, turnaround)` | Starts every point at its planned time. |
| `link` | `link(self, before: Point, after: Point, lag: float) -> None` | Requires time[after] >= time[before] + lag, but never more than the plan allowed. |
| `stop_time` | `stop_time(self, i: int) -> int` | Planned minimum wait after movement i before the same train leaves. |
| `own_train` | `own_train(self) -> None` | A train arrives after running and leaves after stopping. |
| `lines` | `lines(self) -> None` | Keeps the planned order and spacing on every running line. |
| `stations` | `stations(self) -> None` | A train may not set off towards a station track until the one before has left it. |
| `connections` | `connections(self, max_hold: int) -> None` | Holds connecting trains for late feeders, up to a limit. |
| `missed` | `missed(self, times: Dict[Point, int]) -> List[Tuple[int, str, int]]` | Connections that left before the feeder's passengers could board. |
| `closed_until` | `closed_until(self, point: Point, time: float) -> float` | Pushes a departure past any unplanned closure it would run into. |
| `solve` | `solve(self) -> Tuple[Dict[Point, int], bool]` | Propagates lateness earliest-first until every relation holds. |

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `execute` | `execute(graph: RailwayGraph, trains: Dict[int, RouteConfig], events: List[ScheduleEvent], disruption: Disruption, headway: float, default_dwell: int, max_connection_hold: int, allowance: float, min_turnaround: int) -> Outcome` | Works out actual times for every planned movement. |

---

## Module: [`core/logger.py`](../core/logger.py)
**Description:** Smart Rail Structured Logging & Diagnostic Error Handler.

Provides multi-handler rotating logging to smart_rail.log and console,
with traceback capture, exception isolation, and graceful recovery utilities.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `setup_logger` | `setup_logger(log_file: str, level: str, max_bytes: int, backup_count: int) -> logging.Logger` | Configures and initializes the centralized rotating file and console logger. |
| `get_logger` | `get_logger() -> logging.Logger` | Returns the singleton logger instance, creating it with defaults if uninitialized. |

---

## Module: [`core/models.py`](../core/models.py)
**Description:** Smart Rail Core Data Models.

Scheduled movements, runtime train state and train manifests. The network itself
lives in core/network.py and is re-exported here.

### Classes

#### `class ScheduleEvent` (Line 17)
One booked movement along a track section.

#### `class TrainAgent` (Line 33)
Runtime state of one train.

#### `class RouteConfig` (Line 55)
What one train is asked to do, and how it performs. Times are seconds.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `runs_once` | `runs_once(self) -> bool` | Timetabled or connecting trains describe one particular trip. |
| `trip_stops` | `trip_stops(self, trip: int) -> List[str]` | Stops for the given trip number (0 is the first). |

---

## Module: [`core/network.py`](../core/network.py)
**Description:** Smart Rail Railway Network.

Stations (platforms, sidings, junctions) and the track sections joining them
(parallel tracks, signalling blocks, speed limits, gradients, closures).

### Classes

#### `class RailwayGraph` (Line 17)
Undirected network of stations and track sections, backed by NetworkX.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, default_speed_kmh: float, km_per_unit: float)` | Initializes an empty network. |
| `add_station` | `add_station(self, name: str, x: int, y: int, platforms: Optional[int], platform_lengths: Optional[List[float]], sidings: Optional[List[float]], junction: bool) -> bool` | Adds a station at drawing position (x, y). |
| `station_tracks` | `station_tracks(self, name: str, default_platforms: int) -> List[StationTrack]` | Lists the places a train can occupy at a station. |
| `add_track` | `add_track(self, u: str, v: str, length_km: Optional[float], speed_kmh: Optional[float], tracks: Optional[int], blocks: Optional[int], gradient_permille: Optional[float], bidirectional: Optional[bool]) -> bool` | Joins two stations. |
| `gradient` | `gradient(self, u: str, v: str) -> float` | Gradient in permille when travelling from u to v. |
| `lines_for` | `lines_for(self, u: str, v: str) -> List[int]` | Indices of the parallel lines a train may use from u to v. |
| `run_time` | `run_time(self, u: str, v: str, max_speed_kmh: Optional[float], acceleration: Optional[float], braking: Optional[float]) -> int` | Whole seconds to run from u to v, limited by both the track and the train. |
| `close_track` | `close_track(self, u: str, v: str, start: int, end: int) -> None` | Closes a track section between two times (seconds). |
| `close_station` | `close_station(self, name: str, start: int, end: int) -> None` | Closes a station between two times (seconds). |
| `remove_station` | `remove_station(self, name: str) -> bool` | Removes a station and all connected tracks. |
| `remove_track` | `remove_track(self, u: str, v: str) -> bool` | Removes the section between u and v. |
| `has_station` | `has_station(self, name: str) -> bool` | Checks if a station exists. |
| `parse_route` | `parse_route(self, text: str) -> Tuple[List[str], List[str]]` | Parses typed station names separated by commas or spaces. |
| `get_all_edges` | `get_all_edges(self) -> List[Tuple[str, str]]` | Returns all track sections. |
| `get_pos` | `get_pos(self, node_name: str) -> Tuple[int, int]` | Returns the drawing position of a station. |
| `clear` | `clear(self) -> None` | Clears the whole network. |

---

## Module: [`core/physics.py`](../core/physics.py)
**Description:** Smart Rail Train Performance Physics.

Constant-rate acceleration and braking, adjusted for gradient, up to a speed limit.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `gradient_rates` | `gradient_rates(acceleration: float, braking: float, gradient_permille: float) -> Tuple[float, float]` | Adjusts level-track rates for a gradient (positive is uphill). |
| `run_seconds` | `run_seconds(metres: float, speed_ms: float, acceleration: Optional[float], braking: Optional[float]) -> float` | Seconds to cover a distance with a top speed. |

---

## Module: [`core/scenario_format.py`](../core/scenario_format.py)
**Description:** Smart Rail Map File Format.

Converts between the JSON structure of a map file and the network and manifests.
Map files give times in minutes; everything in memory is seconds.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `_seconds` | `_seconds(minutes: float) -> int` | Converts file minutes to seconds. |
| `graph_from_dict` | `graph_from_dict(data: dict, default_speed_kmh: float) -> RailwayGraph` | Builds the network, including planned closures, from map file data. |
| `trains_from_dict` | `trains_from_dict(data: dict, graph: RailwayGraph) -> Dict[int, RouteConfig]` | Reads the train manifests, dropping stops the network does not have. |
| `_station_entry` | `_station_entry(graph: RailwayGraph, name: str, pos: Tuple[int, int]) -> dict` | File form of one station, omitting defaults. |
| `_train_entry` | `_train_entry(cfg: RouteConfig) -> dict` | File form of one train, omitting defaults. |
| `scenario_to_dict` | `scenario_to_dict(name: str, description: str, graph: RailwayGraph, trains: Dict[int, RouteConfig]) -> dict` | Produces the complete map file structure. |

---

## Module: [`core/scenario_manager.py`](../core/scenario_manager.py)
**Description:** Smart Rail Scenario Manager & JSON Serialization Engine.

Scans, loads, validates, and exports railway topology maps and train manifests
to and from JSON files located in data/maps/.

### Classes

#### `class ScenarioManager` (Line 16)
Manages discovery, loading, and persistence of railway maps in JSON format.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, maps_dir: str)` | Initializes scenario manager with target maps directory. |
| `scan_scenarios` | `scan_scenarios(self) -> List[str]` | Scans data/maps/ for all available .json scenario files. |
| `load_scenario` | `load_scenario(self, name: str, default_speed_kmh: float) -> Tuple[RailwayGraph, Dict[int, RouteConfig], str]` | Loads a railway graph and train manifest from a named JSON map file. |
| `save_scenario` | `save_scenario(self, name: str, graph: RailwayGraph, trains: Dict[int, RouteConfig], description: str) -> Tuple[bool, str]` | Serializes the current network topology and train fleet into a JSON file. |

---

## Module: [`core/schedule_validator.py`](../core/schedule_validator.py)
**Description:** Smart Rail Independent Schedule Validator.

Re-checks a finished schedule against the network and train manifests. It shares no
logic with the schedulers or their reservation table, so it can catch their mistakes.

### Classes

#### `class ValidationReport` (Line 16)
Outcome of validating one schedule.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `ok` | `ok(self) -> bool` | True when no rule was broken. |

#### `class _Journey` (Line 74)
Walks one train's movements in order and collects its station stays.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph, cfg, by_train, dwell, rates, report, stays)` | Holds what is needed to check one train. |
| `fail` | `fail(self, message: str) -> None` | Records a violation for this train. |
| `stops_for` | `stops_for(self, trip: int) -> List[str]` | Requested stops of a trip, without repeated neighbours. |
| `call` | `call(self, trip: int, index: int) -> dict` | Timetable details of one stop. |
| `stay` | `stay(self, station, track, start, end, calling, waiting) -> None` | Notes that the train occupies a station track. |
| `check` | `check(self) -> None` | Checks continuity, timing, stop order and timetable. |
| `between` | `between(self, previous, evt, reached, trip, label) -> None` | Checks the change from one movement to the next within a trip. |
| `connections` | `connections(self, evt, trip) -> None` | Checks that a departure waits for the trains it must connect with. |
| `finish` | `finish(self, last, trip) -> None` | Adds the stay at the end of a trip. |
| `run_time` | `run_time(self, evt, from_rest, to_rest) -> None` | Checks a movement is no faster than the track, train, gradient and braking allow. |

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `validate_schedule` | `validate_schedule(graph: RailwayGraph, trains: Dict[int, RouteConfig], events: List[ScheduleEvent], min_headway: float, dwell: int, default_platforms: int, acceleration: float, braking: float) -> ValidationReport` | Checks every train's journey, every running line, station track and closure. |
| `_check_lines` | `_check_lines(graph, events, headway, report) -> None` | Checks spacing between different trains on each running line. |
| `_check_station_tracks` | `_check_station_tracks(graph, trains, stays, default_platforms, report) -> None` | Checks each station track holds one suitable train at a time. |
| `_check_closures` | `_check_closures(graph, events, stays, report) -> None` | Checks nothing uses a section or station while it is closed. |

---

## Module: [`core/simulation_engine.py`](../core/simulation_engine.py)
**Description:** Smart Rail Discrete Simulation Engine & Multi-Agent Physics Stepper.

Coordinates discrete simulation ticks, dynamic train agent physics updates,
multi-algorithm deconfliction dispatching, and live telemetry tracking.

### Classes

#### `class SimulationEngine` (Line 16)
Controls the discrete temporal progression and multi-agent physics loop.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph: RailwayGraph, config_manager: ConfigManager)` | Initializes simulation engine with reference graph and configuration. |
| `set_algorithm` | `set_algorithm(self, algo_name: str) -> None` | Dynamically switches the active deconfliction algorithm solver. |
| `_apply_station_config` | `_apply_station_config(self) -> None` | Passes platform and dwell settings from config to the active solver. |
| `update_graph` | `update_graph(self, new_graph: RailwayGraph) -> None` | Updates graph topology reference in both engine and scheduler. |
| `reset` | `reset(self, train_agents: Dict[int, TrainAgent], planned_events: List[ScheduleEvent]) -> None` | Resets the simulation to editor mode and clears run states. |
| `start` | `start(self, train_route_configs: Dict[int, RouteConfig], train_agents: Dict[int, TrainAgent], planned_events: List[ScheduleEvent]) -> bool` | Pre-computes 24-hour schedule and bootstraps runtime train agents. |
| `_validate_plan` | `_validate_plan(self, train_route_configs: Dict[int, RouteConfig], planned_events: List[ScheduleEvent]) -> None` | Checks the pre-planned day with the independent validator and logs any breaks. |
| `_mark_unroutable` | `_mark_unroutable(self, tid: int) -> None` | Records a train whose stops are not all connected, so it stays parked. |
| `_plan_trip` | `_plan_trip(self, cfg: RouteConfig, start_time: int) -> List[ScheduleEvent]` | Books a train's next trip, turning round if it did not end where it began. |
| `schedule_agent_loop` | `schedule_agent_loop(self, tid: int, start_time: int, train_agents: Dict[int, TrainAgent], train_route_configs: Dict[int, RouteConfig]) -> None` | Books the next trip of a train that has finished, unless it runs only once. |
| `_update_presence` | `_update_presence(self, agent: TrainAgent) -> None` | Sets whether a train is on a track or platform right now (display only). |
| `update_tick` | `update_tick(self, train_agents: Dict[int, TrainAgent], train_route_configs: Dict[int, RouteConfig], step: int) -> None` | Advances the simulation by `step` seconds across all train agents. |
| `_advance_events` | `_advance_events(self, agent: TrainAgent) -> None` | Finishes and starts movements until the agent matches the current time. |

---

## Module: [`generators/__init__.py`](../generators/__init__.py)
**Description:** Smart Rail Procedural Generators Package.

---

## Module: [`generators/map_generator.py`](../generators/map_generator.py)
**Description:** Smart Rail Procedural Railway Topology & Fleet Generator.

Generates connected random railway graphs using Euclidean distance-based
spanning trees with cross-link tracks and valid multi-stop train manifests.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `generate_random_map` | `generate_random_map(num_stations: int, area_width: int, area_height: int, extra_tracks_ratio: float) -> Tuple[RailwayGraph, Dict[int, RouteConfig]]` | Procedurally generates a guaranteed-connected planar railway network. |
| `generate_random_trains` | `generate_random_trains(graph: RailwayGraph, count: int) -> Dict[int, RouteConfig]` | Generates procedural train manifests with varied stops, priority tiers, and colors. |

---

## Module: [`importers/__init__.py`](../importers/__init__.py)
**Description:** Smart Rail Data Importers.

Each turns a local file in a public format into the map file structure of
core/scenario_format.py. Nothing is downloaded.

---

## Module: [`importers/common.py`](../importers/common.py)
**Description:** Smart Rail Importer Helpers.

Geography shared by the importers.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `haversine_km` | `haversine_km(a: Tuple[float, float], b: Tuple[float, float]) -> float` | Great-circle distance between two (latitude, longitude) points. |
| `drawing_positions` | `drawing_positions(coordinates: Dict[str, Tuple[float, float]], width: int, height: int, margin: int) -> Dict[str, Tuple[int, int]]` | Scales (latitude, longitude) points to screen positions, north up. |
| `unique_name` | `unique_name(wanted: str, taken: set) -> str` | Returns the name, numbered if it is already used. |

---

## Module: [`importers/gtfs.py`](../importers/gtfs.py)
**Description:** GTFS Timetable Importer.

Reads stops.txt, stop_times.txt and trips.txt from a GTFS folder or zip file. Each
rail trip becomes a train with booked times. GTFS has no track layout, so sections
are inferred between stops with straight-line lengths: replace them with real
infrastructure (OpenStreetMap or railML) before trusting run times.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `read_table` | `read_table(source: str, name: str) -> List[dict]` | Reads one GTFS text file from a folder or zip. |
| `parse_time` | `parse_time(text: str) -> int` | Seconds after midnight from HH:MM:SS; hours may exceed 23. |
| `_sections` | `_sections(pairs: Dict[frozenset, float], detour: float) -> List[tuple]` | Drops links that only skip stops: ones another route covers about as directly. |
| `import_gtfs` | `import_gtfs(source: str, service_id: Optional[str], limit: Optional[int]) -> dict` | Converts a GTFS feed to map file data. |

---

## Module: [`importers/osm.py`](../importers/osm.py)
**Description:** OpenStreetMap Importer.

Reads an Overpass API JSON extract holding railway ways and station nodes, for
example the saved result of:

    [out:json];
    (way["railway"="rail"](area); node["railway"~"station|halt"](area););
    (._;>;);
    out body;

Lengths follow the mapped geometry. Speed limits and track counts are only as good
as the OpenStreetMap tags; check them before relying on timings.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `parse_speed` | `parse_speed(text: Optional[str]) -> Optional[float]` | Reads a maxspeed tag in km/h or mph. |
| `_station_name` | `_station_name(tags: dict) -> Optional[str]` | A Latin-script name if there is one, the local name if not, else None. |
| `_read` | `_read(data: dict)` | Splits an extract into node positions, rail adjacency and station nodes. |
| `_merge` | `_merge(positions, adjacency, seeds: list, radius_km: float)` | Collapses the track within a radius of each seed node into that seed. |
| `_snap` | `_snap(positions, adjacency, stations, within_km: float) -> Dict[int, str]` | Attaches each station to the nearest point on the track. |
| `_tidy` | `_tidy(sections: Dict[frozenset, list], junctions: set) -> None` | Removes junctions that lead nowhere and joins sections through plain ones. |
| `_track_count` | `_track_count(routes: list) -> int` | Running lines between two points: mapped side by side, or tagged. |
| `_chain` | `_chain(start: int, step: int, adjacency, keys: set)` | Follows plain track from one key point to the next. |
| `_renamed` | `_renamed(pair: frozenset, local: Dict[str, str])` | The pair with each replaced local name swapped for its placeholder. |
| `import_osm` | `import_osm(path: str, snap_within_km: float, merge_km: float) -> dict` | Converts an Overpass JSON file to map file data. |

---

## Module: [`importers/railml.py`](../importers/railml.py)
**Description:** railML Infrastructure Importer.

Supports a subset of railML 2.x infrastructure: operation control points (ocp) with
optional geoCoord, and tracks whose ends reference an ocp through macroscopicNode.
Section length comes from the begin and end positions (metres), the speed limit
from the lowest speedChange vMax, and tracks joining the same two points count as
parallel. Signals, switches and rolling stock are not read.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `_local` | `_local(element: ET.Element) -> str` | Tag name without its XML namespace. |
| `_find_all` | `_find_all(root: ET.Element, name: str) -> List[ET.Element]` | All descendants with a tag name, ignoring namespaces. |
| `_end` | `_end(track: ET.Element, tag: str) -> Optional[tuple]` | (ocp id, position in metres) of a track end, if it references an ocp. |
| `import_railml` | `import_railml(path: str) -> dict` | Converts a railML 2.x infrastructure file to map file data. |

---

## Module: [`main.py`](../main.py)
**Description:** Smart Rail: Multi-Train AI Scheduling & Conflict Resolution Simulator.

Top-level application entry point initializing data-driven configuration,
structured logging, modular UI, algorithms, and simulation lifecycle.

### Classes

#### `class App` (Line 34)
Main application controller managing GUI events, simulation stepping, and rendering.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self)` | Initializes configuration, logging, display window, and core managers. |
| `to_screen` | `to_screen(self, x: float, y: float) -> Tuple[int, int]` | Converts world coordinates to screen pixel coordinates. |
| `to_world` | `to_world(self, sx: float, sy: float) -> Tuple[float, float]` | Converts screen pixel coordinates to world coordinates. |
| `load_scenario` | `load_scenario(self, name: str) -> None` | Loads a named scenario map from JSON. |
| `cycle_scenario` | `cycle_scenario(self) -> None` | Cycles to the next available scenario map. |
| `generate_random_network` | `generate_random_network(self) -> None` | Procedurally generates a connected random railway topology. |
| `save_current_map` | `save_current_map(self) -> None` | Saves active network to a JSON file. |
| `add_custom_train` | `add_custom_train(self) -> None` | Registers or updates a train manifest from UI inputs. |
| `delete_selected_train` | `delete_selected_train(self) -> None` | Removes the selected train cleanly. |
| `toggle_simulation` | `toggle_simulation(self) -> None` | Toggles simulation execution state. |
| `handle_events` | `handle_events(self) -> bool` | Processes Pygame window, UI widgets, and mouse events. |
| `_handle_add_station` | `_handle_add_station(self) -> None` | No docstring provided. |
| `_handle_mouse_down` | `_handle_mouse_down(self, event, panel_w) -> None` | No docstring provided. |
| `_handle_button_press` | `_handle_button_press(self, elem) -> None` | No docstring provided. |
| `draw` | `draw(self) -> None` | Renders all graphics, UI sidebar tabs, HUD overlay, and flips display. |
| `run` | `run(self) -> None` | Main application lifecycle and 60 FPS event loop. |

---

## Module: [`tests/check_coverage.py`](../tests/check_coverage.py)
**Description:** Checks that every function, method and class is exercised by the tests.

Runs the test suite under coverage, then checks that each function body in the
project executed at least one line; declarations with nothing to run (field-only
classes, abstract methods) must be named in a test. Exits with status 1 and lists any that did not.

Usage: python tests/check_coverage.py

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `source_files` | `source_files()` | Every project source file. |
| `has_no_runnable_body` | `has_no_runnable_body(node) -> bool` | True for abstract methods and classes that only declare fields. |
| `definitions` | `definitions(path: Path)` | (name, first body line, last line, declaration only) of each function, method and class. |
| `main` | `main() -> int` | Runs the tests with coverage and reports unexercised definitions. |

---

## Module: [`tests/conftest.py`](../tests/conftest.py)
**Description:** Shared test setup: run from the project root with a headless display.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `cfg` | `cfg()` | The project configuration. |
| `line` | `line()` | Builds a straight line of stations 100 km apart. |
| `restore_logging` | `restore_logging()` | Command-line tools silence logging; undo that after each test. |

---

## Module: [`tools/__init__.py`](../tools/__init__.py)
**Description:** Smart Rail Command-Line Tools. Run from the project root: python -m tools.<name>

---

## Module: [`tools/check_schedules.py`](../tools/check_schedules.py)
**Description:** Command-line schedule check: plans every map with every algorithm and validates the result.

Usage: python -m tools.check_schedules [--days N]
Exits with status 1 if any schedule breaks a rule.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `run_and_validate` | `run_and_validate(graph, trains, algorithm, cfg, days)` | Simulates the given number of days and validates everything that was booked. |
| `main` | `main() -> int` | Validates all shipped maps and prints one line per map and algorithm. |

---

## Module: [`tools/import_map.py`](../tools/import_map.py)
**Description:** Command-line map import.

Examples:
    python -m tools.import_map osm extract.json data/maps/region.json
    python -m tools.import_map gtfs feed.zip data/maps/timetable.json --service WEEKDAY
    python -m tools.import_map railml network.xml data/maps/network.json

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `main` | `main(argv) -> int` | Converts one input file into a map file. |

---

## Module: [`tools/optimise.py`](../tools/optimise.py)
**Description:** Command-line booking-order optimiser.

Example:
    python -m tools.optimise egypt --iterations 300
    .venv/bin/python -m tools.optimise hub --exact --seconds 60

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `exact` | `exact(graph, trains, cfg, seconds: float) -> int` | Runs the CP-SAT planner and reports it against first-fit. |
| `main` | `main(argv) -> int` | Optimises one map and prints the result against the baselines. |

---

## Module: [`tools/simulate.py`](../tools/simulate.py)
**Description:** Command-line what-if studies.

Plans each map, runs many randomised days and compares the results.

Examples:
    python -m tools.simulate egypt --runs 200
    python -m tools.simulate egypt egypt_loop.json --algorithm PRIORITY_EDF --json result.json
    python -m tools.simulate egypt --close "Cairo,Suez,60,180"

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `load_map` | `load_map(name: str, cfg: ConfigManager)` | Loads a map by file path or by name under data/maps. |
| `parse_closure` | `parse_closure(text: str) -> tuple` | Turns "A,B,from_min,to_min" (section) or "A,from_min,to_min" (station) into a closure. |
| `format_report` | `format_report(name: str, result: dict) -> str` | Readable summary of one scenario. |
| `main` | `main(argv) -> int` | Parses arguments, runs each scenario and prints or saves the comparison. |

---

## Module: [`tools/validate.py`](../tools/validate.py)
**Description:** Command-line comparison with recorded arrivals.

The CSV needs the columns train_id, station, arrival (HH:MM).

Example:
    python -m tools.validate egypt observed.csv

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `main` | `main(argv) -> int` | Plans a map and reports how far its arrivals are from the recorded ones. |

---

## Module: [`ui/__init__.py`](../ui/__init__.py)
**Description:** Smart Rail UI Package.

---

## Module: [`ui/event_handler.py`](../ui/event_handler.py)
**Description:** Smart Rail Mouse & Keyboard Interaction Event Handler.

Encapsulates map-level interactions: station selection, track linking,
right-click deletion of graph nodes and segments, and train manifest picking.

### Classes

#### `class MapInteractionHandler` (Line 14)
Handles canvas clicks, drag panning, zoom adjustments, and station/track editing.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self)` | Initializes interaction state variables. |
| `handle_map_click` | `handle_map_click(self, event: pygame.event.Event, graph: RailwayGraph, is_editor_mode: bool, zoom: float, to_world_fn) -> Tuple[Optional[str], bool, str]` | Processes map click for station linking or right-click deletion. |

---

## Module: [`ui/ui_views.py`](../ui/ui_views.py)
**Description:** Smart Rail UI Views & Presentation Pipeline.

Renders graph networks, moving trains, HUD overlays, tab panels, and
cached 24-hour spatial-temporal Gantt charts with fully adaptive responsive layouts.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `draw_map_background` | `draw_map_background(surface: pygame.Surface, width: int, height: int, zoom: float, cam_x: float, cam_y: float, cfg: ConfigManager) -> None` | Renders the subtle, transparent-feel dark Cartesian background grid. |
| `draw_map` | `draw_map(surface: pygame.Surface, graph: RailwayGraph, train_agents: Dict[int, TrainAgent], selected_node_for_link: Optional[str], zoom: float, to_screen_fn: Callable[[float, float], Tuple[int, int]], font: pygame.font.Font, cfg: ConfigManager) -> None` | Renders track edges, station nodes, and dynamic moving trains with high-contrast labels. |
| `draw_tab_config` | `draw_tab_config(surface: pygame.Surface, panel_x: int, content_w: int, header_font: pygame.font.Font, font: pygame.font.Font, status_font: pygame.font.Font, sim_speed: float, feedback_message: str, cfg: ConfigManager) -> None` | Renders the CONFIG tab controls, editor guides, and feedback banners. |
| `draw_tab_schedules` | `draw_tab_schedules(surface: pygame.Surface, panel_x: int, content_w: int, header_font: pygame.font.Font, font: pygame.font.Font, status_font: pygame.font.Font, train_route_configs: Dict[int, RouteConfig], train_list_rects: List[Tuple[pygame.Rect, int]], selected_train: Optional[int], feedback_message: str, cfg: ConfigManager) -> None` | Renders the SCHEDULES tab train manifest list, priority tag, and controls. |
| `draw_tab_stats` | `draw_tab_stats(surface: pygame.Surface, panel_x: int, content_w: int, header_font: pygame.font.Font, font: pygame.font.Font, status_font: pygame.font.Font, total_time: float, ops: int, conflicts: int, train_agents: Dict[int, TrainAgent], height: int, cfg: ConfigManager) -> None` | Renders the STATS tab computation telemetry, collision avoidance metrics, and train states. |
| `render_gantt_surface` | `render_gantt_surface(graph: RailwayGraph, events: List[ScheduleEvent], status_font: pygame.font.Font, content_w: int, cfg: ConfigManager) -> pygame.Surface` | Pre-renders the 24-hour spatial-temporal Gantt chart with responsive track row scaling. |
| `draw_tab_table` | `draw_tab_table(surface: pygame.Surface, panel_x: int, content_w: int, header_font: pygame.font.Font, status_font: pygame.font.Font, table_surface: Optional[pygame.Surface], scroll_y: int, sim_time: int, height: int, cfg: ConfigManager) -> None` | Renders the scrollable Gantt viewport and live time indicator cursor. |
| `draw_overlay_info` | `draw_overlay_info(surface: pygame.Surface, header_font: pygame.font.Font, sim_time: int, cfg: ConfigManager) -> None` | Renders the top HUD simulation clock. |

---

## Module: [`ui/ui_widgets.py`](../ui/ui_widgets.py)
**Description:** Smart Rail Responsive UI Widget Construction & Hierarchy Module.

Dynamically computes widget coordinates, spacing, and dimensions based on
window resolution to guarantee clean presentation across all screen aspect ratios.

### Classes

#### `class SimulatorUI` (Line 14)
Constructs and dynamically layouts Pygame-GUI interactive elements in the sidebar.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, manager: pygame_gui.UIManager, cfg: ConfigManager, width: int, height: int)` | Initializes UI widgets using settings from ConfigManager. |
| `get_layout_metrics` | `get_layout_metrics(self) -> Tuple[int, int, int, int]` | Calculates responsive layout metrics for the sidebar. |
| `setup_ui` | `setup_ui(self, active_tab: str, algorithm_name: str, sim_speed: float, scenario_name: str) -> None` | Constructs and responsively positions all sidebar widgets and inputs. |
| `update_visibility` | `update_visibility(self, active_tab: str) -> None` | Toggles widget visibility based on active sidebar tab. |
| `update_stops_dropdown` | `update_stops_dropdown(self, station_names: List[str], active_tab: str) -> None` | Refreshes the station selector dropdown with active network stations. |

---
