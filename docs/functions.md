# Smart Rail: Automated API & Function Directory (`functions.md`)

> **Generated on:** 2026-12-31 23:21:46  
> **Note:** Do not manually edit this file. It is automatically compiled by `scripts/parse_functions.py`.

---

## Module: [`algorithms/__init__.py`](file:////home/kimo/Projects/active/train simulation/algorithms/__init__.py)
**Description:** Smart Rail Algorithms Package.

Hosts individual pathfinding and scheduling deconfliction algorithms:
BFS, DFS, Dijkstra, Floyd-Warshall, Greedy, First Fit, Priority EDF, and Dynamic Reroute.

---

## Module: [`algorithms/base.py`](file:////home/kimo/Projects/active/train simulation/algorithms/base.py)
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

## Module: [`algorithms/bfs.py`](file:////home/kimo/Projects/active/train simulation/algorithms/bfs.py)
**Description:** Breadth-First Search (BFS) Pathfinding Algorithm.

Finds the route between two stations with the fewest intermediate station hops.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `bfs_path` | `bfs_path(graph: RailwayGraph, start: str, end: str) -> List[str]` | Computes unweighted shortest path (fewest station hops) using Breadth-First Search. |

---

## Module: [`algorithms/dfs.py`](file:////home/kimo/Projects/active/train simulation/algorithms/dfs.py)
**Description:** Depth-First Search (DFS) Pathfinding Algorithm.

Explores paths deeply to discover alternative loop-free routes between stations.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `dfs_path` | `dfs_path(graph: RailwayGraph, start: str, end: str) -> List[str]` | Computes a path between two stations using Depth-First Search exploration. |

---

## Module: [`algorithms/dijkstra.py`](file:////home/kimo/Projects/active/train simulation/algorithms/dijkstra.py)
**Description:** Dijkstra Shortest Path Algorithm.

Computes the time-optimal path between stations weighted by track travel durations.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `dijkstra_path` | `dijkstra_path(graph: RailwayGraph, start: str, end: str, max_speed_kmh: Optional[float]) -> List[str]` | Computes time-optimal shortest path using Dijkstra's priority queue algorithm. |

---

## Module: [`algorithms/dynamic_reroute.py`](file:////home/kimo/Projects/active/train simulation/algorithms/dynamic_reroute.py)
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

## Module: [`algorithms/first_fit.py`](file:////home/kimo/Projects/active/train simulation/algorithms/first_fit.py)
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

## Module: [`algorithms/floyd_warshall.py`](file:////home/kimo/Projects/active/train simulation/algorithms/floyd_warshall.py)
**Description:** Floyd-Warshall All-Pairs Shortest Path Algorithm.

Computes the all-pairs distance matrix and intermediate predecessor matrix
for instant O(1) routing across the entire railway graph.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `floyd_warshall_all_pairs` | `floyd_warshall_all_pairs(graph: RailwayGraph) -> Tuple[Dict[Tuple[str, str], float], Dict[Tuple[str, str], Optional[str]]]` | Computes all-pairs shortest paths using the dynamic programming Floyd-Warshall algorithm. |
| `reconstruct_floyd_path` | `reconstruct_floyd_path(next_node: Dict[Tuple[str, str], Optional[str]], start: str, end: str) -> List[str]` | Reconstructs shortest path from Floyd-Warshall next-hop table. |

---

## Module: [`algorithms/greedy.py`](file:////home/kimo/Projects/active/train simulation/algorithms/greedy.py)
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

## Module: [`algorithms/priority_edf.py`](file:////home/kimo/Projects/active/train simulation/algorithms/priority_edf.py)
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

## Module: [`algorithms/reservation.py`](file:////home/kimo/Projects/active/train simulation/algorithms/reservation.py)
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

## Module: [`algorithms/route_search.py`](file:////home/kimo/Projects/active/train simulation/algorithms/route_search.py)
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

## Module: [`analysis/__init__.py`](file:////home/kimo/Projects/active/train simulation/analysis/__init__.py)
**Description:** Smart Rail Analysis: delay studies, booking-order and exact optimisation, validation.

---

## Module: [`analysis/calibration.py`](file:////home/kimo/Projects/active/train simulation/analysis/calibration.py)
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

## Module: [`analysis/cpsat.py`](file:////home/kimo/Projects/active/train simulation/analysis/cpsat.py)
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

## Module: [`analysis/cpsat_rules.py`](file:////home/kimo/Projects/active/train simulation/analysis/cpsat_rules.py)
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

## Module: [`analysis/crowding.py`](file:////home/kimo/Projects/active/train simulation/analysis/crowding.py)
**Description:** How full trains get, and who does not fit.

Everyone takes their quickest journey even if the train is full: riders do not
switch to another line, and two lines over the same track are not shared out. So
this shows where seats run short rather than predicting where people go instead.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `node_flows` | `node_flows(distance: np.ndarray, previous: np.ndarray, trips: np.ndarray) -> np.ndarray` | Trips passing through each node of the journey graph, one row per origin. |
| `crowding` | `crowding(flow: np.ndarray, previous: np.ndarray, spans: List[Tuple[int, int, float]], peak: float) -> Tuple[float, float]` | Riders a day who do not fit, and the busiest section as a share of its seats. |

---

## Module: [`analysis/evolution.py`](file:////home/kimo/Projects/active/train simulation/analysis/evolution.py)
**Description:** Evolutionary search over sets of lines, optionally guided by a learned model.

A population of plans is bred: parents win small tournaments, a child takes some
lines from each and is then changed slightly. With a model, many children are
bred for every one actually rated, and only the most promising are rated.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `crossover` | `crossover(search, first: tuple, second: tuple, trains: int) -> tuple` | A child with some lines of each parent, using no more than the trains there are. |
| `_random_plan` | `_random_plan(search, trains: int) -> tuple` | No docstring provided. |
| `_breed` | `_breed(search, scored: list, trains: int, rates: dict) -> tuple` | No docstring provided. |
| `evolve` | `evolve(search, trains: int, seconds: float, stop: Callable[[], bool], model) -> List[tuple]` | Breeds plans until the time is up. |

---

## Module: [`analysis/lines.py`](file:////home/kimo/Projects/active/train simulation/analysis/lines.py)
**Description:** Lines: which stations a group of shuttling trains calls at, and how long it takes.

### Classes

#### `class Line` (Line 15)
Stations called at, in order, and the number of trains on it.

#### `class Timing` (Line 21)
Run times over a network, for lines that call at every station they pass.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph: RailwayGraph, cfg: ConfigManager)` | No docstring provided. |
| `path` | `path(self, a: str, b: str) -> List[str]` | The quickest way from one place to another, junctions included. |
| `hop` | `hop(self, a: str, b: str) -> Tuple[float, list]` | Seconds from rest at a to rest at b, and (section, seconds) along the way. |
| `one_way` | `one_way(self, stops) -> float` | Seconds from the first stop to the last. |
| `headway` | `headway(self, line: Line) -> float` | Seconds between trains in each direction. |
| `services` | `services(self, line: Line) -> List[Service]` | Both directions as passengers see them, assuming no train is held up. |
| `overload` | `overload(self, lines: List[Line]) -> float` | How far sections are asked to carry more trains than they can. |

---

## Module: [`analysis/optimiser.py`](file:////home/kimo/Projects/active/train simulation/analysis/optimiser.py)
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

## Module: [`analysis/parallel.py`](file:////home/kimo/Projects/active/train simulation/analysis/parallel.py)
**Description:** Several searches at once, each with its own seed, keeping the best plans of all.

A single search can settle on a mediocre plan by bad luck; independent ones are
much less likely to all do so.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `_start_worker` | `_start_worker(event) -> None` | No docstring provided. |
| `one_search` | `one_search(graph: RailwayGraph, cfg: ConfigManager, trains: int, seconds: float, seed: int, stop: Optional[Callable[[], bool]]) -> Tuple[list, int]` | (cost, plan) for the best plans of one search, and how many it tried. |
| `search_all` | `search_all(graph: RailwayGraph, cfg: ConfigManager, trains: int, seconds: float, seed: Optional[int], stop: Callable[[], bool]) -> Tuple[List[tuple], int]` | Runs the number of searches set in the settings, side by side. |

---

## Module: [`analysis/plan_check.py`](file:////home/kimo/Projects/active/train simulation/analysis/plan_check.py)
**Description:** Turns planned lines into trains, books them in the real scheduler and measures
what passengers and trains actually get.

### Classes

#### `class Measured` (Line 20)
A booked day, rated.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `rank` | `rank(self) -> float` | Lower is better. |

#### `class Plan` (Line 35)
The recommended lines, their trains and how they perform.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `to_trains` | `to_trains(lines: List[Line], timing: Timing, colors: list, first_id: int) -> Dict[int, RouteConfig]` | One manifest per train, spaced evenly along each line's cycle. |
| `_trips` | `_trips(events: List[ScheduleEvent]) -> Dict[int, List[List[ScheduleEvent]]]` | No docstring provided. |
| `measure` | `measure(graph: RailwayGraph, trains: Dict[int, RouteConfig], cfg: ConfigManager, algorithm: str) -> Measured` | Books a day of these trains and rates the service they give. |
| `make_plan` | `make_plan(graph: RailwayGraph, cfg: ConfigManager, trains: int, seconds: float, current: Optional[Dict[int, RouteConfig]], algorithm: str, seed: Optional[int], stop: Callable[[], bool], progress: Callable[[str], None]) -> Optional[Plan]` | Searches for lines, then keeps whichever of the best few does best when booked. |
| `clock` | `clock(seconds: int) -> str` | HH:MM within the day. |
| `write_timetable` | `write_timetable(path, plan: Plan) -> None` | Saves every booked movement of the day as a CSV file. |

---

## Module: [`analysis/planner.py`](file:////home/kimo/Projects/active/train simulation/analysis/planner.py)
**Description:** Searches for the lines and train allocation that get passengers around soonest.

First adds one train at a time wherever it helps most, then keeps trying small
changes until the time budget runs out. It is a heuristic: it finds good plans,
not provably the best one.

### Classes

#### `class Search` (Line 20)
One planning run over one network.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph: RailwayGraph, cfg: ConfigManager, seed: Optional[int])` | No docstring provided. |
| `_candidates` | `_candidates(self, graph: RailwayGraph) -> List[tuple]` | Station lists a line could follow: quickest paths between pairs of stations. |
| `_detours` | `_detours(self, graph: RailwayGraph, chosen: list) -> list` | Other sensible ways between the ends of the candidates, where the map has any. |
| `cost` | `cost(self, lines: tuple) -> float` | Average passenger cost of a plan, remembering the best ones. |
| `connected_share` | `connected_share(self, lines: tuple) -> float` | Share of station pairs that can reach each other, changing as needed. |
| `search` | `search(self, trains: int, seconds: float, stop: Callable[[], bool]) -> List[tuple]` | Runs the method chosen in the settings. |
| `build` | `build(self, trains: int, deadline: float, stop: Callable[[], bool]) -> Tuple[float, tuple]` | Adds trains one at a time where each helps most. |
| `cover` | `cover(self, trains: int) -> Tuple[float, tuple]` | Another starting plan: connected lines that reach as many stations as |
| `neighbour` | `neighbour(self, lines: tuple, trains: int) -> Optional[tuple]` | A small random change to a plan. |
| `run` | `run(self, trains: int, seconds: float, stop: Callable[[], bool], progress: Callable[[float], None]) -> List[tuple]` | The best few plans found, cheapest first. |

---

## Module: [`analysis/reports.py`](file:////home/kimo/Projects/active/train simulation/analysis/reports.py)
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

## Module: [`analysis/routes.py`](file:////home/kimo/Projects/active/train simulation/analysis/routes.py)
**Description:** Routes a line could follow between two places, beyond just the quickest one.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `path_time` | `path_time(graph: nx.Graph, path) -> float` | Seconds to run along a path. |
| `alternatives` | `alternatives(graph: nx.Graph, start: str, end: str, count: int, max_detour: float) -> List[list]` | Up to `count` loop-free paths, quickest first. |

---

## Module: [`analysis/service_model.py`](file:////home/kimo/Projects/active/train simulation/analysis/service_model.py)
**Description:** Passenger journey times over a set of train lines.

A line is a list of stations its trains call at, served in both directions. A
passenger waits for a train, rides, and may change lines; the expected wait is
half the gap between trains. Demand between two stations is the product of their
weights (1 unless the map says otherwise).

### Classes

#### `class Service` (Line 25)
One direction of one line, with the times passengers see.

#### `class Score` (Line 34)
Averages over all journeys, in seconds.

#### `class Demand` (Line 52)
Stations and how much travel starts and ends at each.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, graph: RailwayGraph, sample: Optional[Sequence[int]], settings: Optional[dict])` | No docstring provided. |

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `stations_of` | `stations_of(graph: RailwayGraph) -> List[str]` | Places passengers travel between. |
| `_network` | `_network(demand: Demand, services: List[Service], penalty: float)` | The journey graph: station nodes first, then one node per stop of each service. |
| `score` | `score(demand: Demand, services: List[Service], detail: bool, penalty: float, unserved: float) -> Score` | Rates a set of services. With detail, also splits journeys into waiting, |

---

## Module: [`analysis/surrogate.py`](file:////home/kimo/Projects/active/train simulation/analysis/surrogate.py)
**Description:** Small learned models that guess a plan's cost from a description of it, so the
search can skip rating plans that look poor.

### Classes

#### `class Surrogate` (Line 20)
A decision tree, random forest or small neural net over plan features.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, kind: str, search)` | No docstring provided. |
| `features` | `features(self, plan: tuple) -> np.ndarray` | Trains an hour past each station, and a few figures about the whole plan. |
| `remember` | `remember(self, plan: tuple, cost: float) -> None` | Adds a rated plan to the training data. |
| `_new_model` | `_new_model(self)` | No docstring provided. |
| `ready` | `ready(self) -> bool` | Trains or retrains when due; True once there is a model. |
| `pick` | `pick(self, plans: list, count: int) -> list` | The plans predicted cheapest, keeping a few at random so it can be proven wrong. |

---

## Module: [`analysis/tndp.py`](file:////home/kimo/Projects/active/train simulation/analysis/tndp.py)
**Description:** The standard transit network design problem, solved with the planner's search.

A fixed number of routes is chosen to minimise the average journey: time on
board plus a fixed penalty per change. There is no waiting, stopping or
capacity, which is how published results on benchmarks such as Mandl's are
measured. Times are in seconds.

### Classes

#### `class Instance` (Line 24)
Streets with their driving times, and trips between every pair of stops.

#### `class _Demand` (Line 42)
No class docstring provided.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, data: Instance)` | No docstring provided. |

#### `class _Timing` (Line 51)
Driving times only: no stops, turnarounds or signalling.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, streets: nx.Graph)` | No docstring provided. |
| `one_way` | `one_way(self, stops) -> float` | Seconds from the first stop to the last. |
| `headway` | `headway(self, line: Line) -> float` | Only used to share out spare trains. |
| `services` | `services(self, line: Line) -> List[Service]` | Both directions, with no waiting. |
| `overload` | `overload(self, lines: List[Line]) -> float` | Streets never fill up in this problem. |

#### `class RouteSearch` (Line 98)
The planner's search with benchmark rules. Each "train" stands for one route.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, data: Instance, cfg: ConfigManager, seed: int, shortest_only: bool, fewest: int, most: int)` | No docstring provided. |
| `cost` | `cost(self, lines: tuple) -> float` | Average journey with the change penalty; impossible trips cost a day. |

#### `class Result` (Line 124)
The published measures for a route set.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `instance` | `instance(times: Sequence[Sequence[float]], trips: Sequence[Sequence[float]]) -> Instance` | From square matrices in seconds; a time of 0 or infinity means no street. |
| `route_pool` | `route_pool(streets: nx.Graph, shortest_only: bool, fewest: int, most: int, choices: int, max_detour: float) -> List[tuple]` | Routes the search may choose from. |
| `evaluate` | `evaluate(data: Instance, routes: Sequence[tuple]) -> Result` | Rates a route set independently of the search's own arithmetic. |
| `solve` | `solve(data: Instance, cfg: ConfigManager, routes: int, seconds: float, seed: int, shortest_only: bool, method: Optional[str]) -> List[tuple]` | The best route set one search finds. |
| `read_matrix` | `read_matrix(path) -> List[List[float]]` | A square matrix of whitespace-separated numbers, one row per non-blank line. |
| `load` | `load(folder, name: str) -> Instance` | Reads <name>TravelTimes.txt (minutes) and <name>Demand.txt from a folder. |

---

## Module: [`analysis/variables.py`](file:////home/kimo/Projects/active/train simulation/analysis/variables.py)
**Description:** Every number the planner depends on: where it lives in the configuration, what
it is called and the range it may take.

### Classes

#### `class Variable` (Line 12)
One adjustable setting.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `value_of` | `value_of(cfg, variable: Variable) -> float` | The variable's value now. |
| `set_value` | `set_value(cfg, section: str, key: str, value) -> None` | Changes one setting without altering any dictionary shared with others. |
| `snapshot` | `snapshot(cfg) -> Dict[str, object]` | Every adjustable setting and the method, by 'section.key'. |
| `apply` | `apply(cfg, values: Dict[str, object]) -> None` | Uses saved values, skipping unknown ones and keeping numbers within range. |
| `load_saved` | `load_saved(cfg, path: Path) -> None` | Applies the settings file, if there is a readable one. |
| `save` | `save(cfg, path: Path) -> None` | Writes the settings file. |

---

## Module: [`core/__init__.py`](file:////home/kimo/Projects/active/train simulation/core/__init__.py)
**Description:** Smart Rail Core Package.

---

## Module: [`core/config_manager.py`](file:////home/kimo/Projects/active/train simulation/core/config_manager.py)
**Description:** Smart Rail Configuration Manager & Schema Validator.

Loads data-driven configuration from data/config.json with comprehensive validation,
fallback default recovery, and runtime config access.

### Classes

#### `class ConfigManager` (Line 132)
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

## Module: [`core/execution.py`](file:////home/kimo/Projects/active/train simulation/core/execution.py)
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

## Module: [`core/logger.py`](file:////home/kimo/Projects/active/train simulation/core/logger.py)
**Description:** Smart Rail Structured Logging & Diagnostic Error Handler.

Provides multi-handler rotating logging to smart_rail.log and console,
with traceback capture, exception isolation, and graceful recovery utilities.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `setup_logger` | `setup_logger(log_file: str, level: str, max_bytes: int, backup_count: int) -> logging.Logger` | Configures and initializes the centralized rotating file and console logger. |
| `get_logger` | `get_logger() -> logging.Logger` | Returns the singleton logger instance, creating it with defaults if uninitialized. |

---

## Module: [`core/models.py`](file:////home/kimo/Projects/active/train simulation/core/models.py)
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

## Module: [`core/network.py`](file:////home/kimo/Projects/active/train simulation/core/network.py)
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

## Module: [`core/physics.py`](file:////home/kimo/Projects/active/train simulation/core/physics.py)
**Description:** Smart Rail Train Performance Physics.

Constant-rate acceleration and braking, adjusted for gradient, up to a speed limit.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `gradient_rates` | `gradient_rates(acceleration: float, braking: float, gradient_permille: float) -> Tuple[float, float]` | Adjusts level-track rates for a gradient (positive is uphill). |
| `run_seconds` | `run_seconds(metres: float, speed_ms: float, acceleration: Optional[float], braking: Optional[float]) -> float` | Seconds to cover a distance with a top speed. |

---

## Module: [`core/scenario_format.py`](file:////home/kimo/Projects/active/train simulation/core/scenario_format.py)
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

## Module: [`core/scenario_manager.py`](file:////home/kimo/Projects/active/train simulation/core/scenario_manager.py)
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

## Module: [`core/schedule_validator.py`](file:////home/kimo/Projects/active/train simulation/core/schedule_validator.py)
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

## Module: [`core/simulation_engine.py`](file:////home/kimo/Projects/active/train simulation/core/simulation_engine.py)
**Description:** Smart Rail Discrete Simulation Engine & Multi-Agent Physics Stepper.

Coordinates discrete simulation ticks, dynamic train agent physics updates,
multi-algorithm deconfliction dispatching, and live telemetry tracking.

### Classes

#### `class SimulationEngine` (Line 17)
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

## Module: [`generators/__init__.py`](file:////home/kimo/Projects/active/train simulation/generators/__init__.py)
**Description:** Smart Rail Procedural Generators Package.

---

## Module: [`generators/fleet.py`](file:////home/kimo/Projects/active/train simulation/generators/fleet.py)
**Description:** Random trains for any network.

A route is the quickest path between two stations, and every station along it is
a stop, so "stations on a route" is exactly what the train calls at. Junctions
are passed through and not counted.

### Classes

#### `class RoutesTooLong` (Line 15)
No route in the network has as many stations as asked for.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, longest: int)` | No docstring provided. |

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `_routes_from` | `_routes_from(graph: RailwayGraph, start: str) -> List[List[str]]` | The stations along the quickest path from start to every other station. |
| `_pick_route` | `_pick_route(graph: RailwayGraph, starts: List[str], low: int, high: int) -> Tuple[Optional[list], int]` | A random route within the limits, or None and the longest one seen. |
| `generate_random_trains` | `generate_random_trains(graph: RailwayGraph, count: int, min_stops: int, max_stops: int, colors: Optional[Sequence[tuple]], first_id: int) -> Dict[int, RouteConfig]` | Makes trains with random routes, priorities and departure times. |

---

## Module: [`generators/map_generator.py`](file:////home/kimo/Projects/active/train simulation/generators/map_generator.py)
**Description:** Smart Rail Procedural Railway Topology & Fleet Generator.

Generates connected random railway graphs using Euclidean distance-based
spanning trees with cross-link tracks and valid multi-stop train manifests.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `generate_random_map` | `generate_random_map(num_stations: int, area_width: int, area_height: int, extra_tracks_ratio: float) -> Tuple[RailwayGraph, Dict[int, RouteConfig]]` | Procedurally generates a guaranteed-connected planar railway network. |

---

## Module: [`importers/__init__.py`](file:////home/kimo/Projects/active/train simulation/importers/__init__.py)
**Description:** Smart Rail Data Importers.

Each turns a local file in a public format into the map file structure of
core/scenario_format.py. Only importers/online.py downloads anything.

---

## Module: [`importers/common.py`](file:////home/kimo/Projects/active/train simulation/importers/common.py)
**Description:** Smart Rail Importer Helpers.

Geography shared by the importers.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `haversine_km` | `haversine_km(a: Tuple[float, float], b: Tuple[float, float]) -> float` | Great-circle distance between two (latitude, longitude) points. |
| `drawing_positions` | `drawing_positions(coordinates: Dict[str, Tuple[float, float]], width: int, height: int, margin: int) -> Dict[str, Tuple[int, int]]` | Scales (latitude, longitude) points to screen positions, north up. |
| `unique_name` | `unique_name(wanted: str, taken: set) -> str` | Returns the name, numbered if it is already used. |

---

## Module: [`importers/gtfs.py`](file:////home/kimo/Projects/active/train simulation/importers/gtfs.py)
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

## Module: [`importers/online.py`](file:////home/kimo/Projects/active/train simulation/importers/online.py)
**Description:** Fetches a place's railway from OpenStreetMap and turns it into a map file.

Nominatim finds the place by name and an Overpass server returns its track and
stations. Both are free shared services: one search per click, nothing in bulk.
OpenStreetMap holds no timetables, so the map has no trains.

### Classes

#### `class ImportFailed` (Line 19)
A problem worth showing to the user, as a template so it can be translated.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, template: str)` | No docstring provided. |

#### `class Place` (Line 28)
One match for a typed name.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `short_name` | `short_name(self) -> str` | The first part of the label. |

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `fetch` | `fetch(cfg: ConfigManager, url: str, form: Optional[dict], opener: Callable, language: str) -> bytes` | Downloads a page, sending form data as a POST. |
| `search_places` | `search_places(cfg: ConfigManager, text: str, opener: Callable, language: str) -> List[Place]` | Places matching a typed city, region or country. |
| `overpass_query` | `overpass_query(place: Place, include_urban: bool, timeout: int) -> str` | The request for a place's track and stations. |
| `file_stem` | `file_stem(name: str) -> str` | A safe file name for a place. |
| `import_place` | `import_place(cfg: ConfigManager, place: Place, maps_dir, include_urban: bool, opener: Callable) -> Tuple[Path, dict]` | Downloads a place's railway and writes a new map file, never replacing one. |

---

## Module: [`importers/osm.py`](file:////home/kimo/Projects/active/train simulation/importers/osm.py)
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
| `parse_tracks` | `parse_tracks(text) -> int` | Reads a tracks tag, taking anything unreadable as a single line. |
| `parse_speed` | `parse_speed(text: Optional[str]) -> Optional[float]` | Reads a maxspeed tag in km/h or mph. |
| `_station_name` | `_station_name(tags: dict) -> Optional[str]` | A Latin-script name if there is one, the local name if not, else None. |
| `_arabic_names` | `_arabic_names(data: dict) -> Dict[str, str]` | Arabic names of stations, keyed by the name the map uses. |
| `_read` | `_read(data: dict, include_urban: bool)` | Splits an extract into node positions, rail adjacency and station nodes. |
| `_merge` | `_merge(positions, adjacency, seeds: list, radius_km: float)` | Collapses the track within a radius of each seed node into that seed. |
| `_snap` | `_snap(positions, adjacency, stations, within_km: float) -> Dict[int, str]` | Attaches each station to the nearest point on the track. |
| `_tidy` | `_tidy(sections: Dict[frozenset, list], junctions: set) -> None` | Removes junctions that lead nowhere and joins sections through plain ones. |
| `_track_count` | `_track_count(routes: list) -> int` | Running lines between two points: mapped side by side, or tagged. |
| `_chain` | `_chain(start: int, step: int, adjacency, keys: set)` | Follows plain track from one key point to the next. |
| `_renamed` | `_renamed(pair: frozenset, local: Dict[str, str])` | The pair with each replaced local name swapped for its placeholder. |
| `import_osm` | `import_osm(path: str, snap_within_km: float, merge_km: float, include_urban: bool) -> dict` | Converts an Overpass JSON file to map file data. |

---

## Module: [`importers/railml.py`](file:////home/kimo/Projects/active/train simulation/importers/railml.py)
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

## Module: [`main.py`](file:////home/kimo/Projects/active/train simulation/main.py)
**Description:** Smart Rail: Multi-Train AI Scheduling & Conflict Resolution Simulator.

Top-level application entry point: configuration, logging and the main window.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `create_app` | `create_app() -> QApplication` | The Qt application, made once per process. |
| `main` | `main() -> int` | Runs the simulator until its window is closed. |

---

## Module: [`tests/check_coverage.py`](file:////home/kimo/Projects/active/train simulation/tests/check_coverage.py)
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

## Module: [`tests/conftest.py`](file:////home/kimo/Projects/active/train simulation/tests/conftest.py)
**Description:** Shared test setup: run from the project root with a headless display.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `english` | `english(tmp_path, monkeypatch)` | Every test starts in English and never touches the user's saved choice. |
| `cfg` | `cfg()` | The project configuration. |
| `line` | `line()` | Builds a straight line of stations 100 km apart. |
| `restore_logging` | `restore_logging()` | Command-line tools silence logging; undo that after each test. |

---

## Module: [`tools/__init__.py`](file:////home/kimo/Projects/active/train simulation/tools/__init__.py)
**Description:** Smart Rail Command-Line Tools. Run from the project root: python -m tools.<name>

---

## Module: [`tools/benchmark.py`](file:////home/kimo/Projects/active/train simulation/tools/benchmark.py)
**Description:** Compares the search methods, giving each the same time on the same maps.

Example:
    python -m tools.benchmark egypt:8 cairo_alexandria:30 --seconds 20 --seeds 3

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `compare` | `compare(graph, cfg, trains: int, seconds: float, seeds: int, methods) -> dict` | Per method: average rank (lower is better), journey minutes and plans tried. |
| `main` | `main(argv) -> int` | Prints one table per map. |

---

## Module: [`tools/check_schedules.py`](file:////home/kimo/Projects/active/train simulation/tools/check_schedules.py)
**Description:** Command-line schedule check: plans every map with every algorithm and validates the result.

Usage: python -m tools.check_schedules [--days N]
Exits with status 1 if any schedule breaks a rule.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `run_and_validate` | `run_and_validate(graph, trains, algorithm, cfg, days)` | Simulates the given number of days and validates everything that was booked. |
| `main` | `main() -> int` | Validates all shipped maps and prints one line per map and algorithm. |

---

## Module: [`tools/import_city.py`](file:////home/kimo/Projects/active/train simulation/tools/import_city.py)
**Description:** Imports a place's railway from OpenStreetMap by name.

Examples:
    python -m tools.import_city "Alexandria, Egypt"
    python -m tools.import_city London --urban --pick 2

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `main` | `main(argv) -> int` | Finds the place and writes its map file. |

---

## Module: [`tools/import_map.py`](file:////home/kimo/Projects/active/train simulation/tools/import_map.py)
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

## Module: [`tools/mandl.py`](file:////home/kimo/Projects/active/train simulation/tools/mandl.py)
**Description:** Runs the planner's search on Mandl's benchmark network and reports the published measures.

The data is not part of this repository. Put MandlTravelTimes.txt and
MandlDemand.txt (the files of Mumford's benchmark set) in data/benchmarks/mandl.

Example:
    python -m tools.mandl --routes 6 --seconds 20 --seeds 10

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `run` | `run(job: tuple) -> tuple` | (shortest_only, method, seed, result, routes) for one search. |
| `report` | `report(rows: list) -> None` | One line per method and route choice, averaged over the seeds. |
| `main` | `main(argv) -> int` | Runs every method with the planner's routes and with any path, and prints the table. |

---

## Module: [`tools/optimise.py`](file:////home/kimo/Projects/active/train simulation/tools/optimise.py)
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

## Module: [`tools/plan.py`](file:////home/kimo/Projects/active/train simulation/tools/plan.py)
**Description:** Plans routes and a timetable for a map's trains.

Examples:
    python -m tools.plan egypt --trains 8
    python -m tools.plan cairo_alexandria --trains 30 --seconds 60 --csv timetable.csv

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `summary` | `summary(measured: Measured) -> str` | One line of figures, in minutes. |
| `main` | `main(argv) -> int` | Plans and prints the result; optionally saves the map and timetable. |

---

## Module: [`tools/simulate.py`](file:////home/kimo/Projects/active/train simulation/tools/simulate.py)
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

## Module: [`tools/validate.py`](file:////home/kimo/Projects/active/train simulation/tools/validate.py)
**Description:** Command-line comparison with recorded arrivals.

The CSV needs the columns train_id, station, arrival (HH:MM).

Example:
    python -m tools.validate egypt observed.csv

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `main` | `main(argv) -> int` | Plans a map and reports how far its arrivals are from the recorded ones. |

---

## Module: [`ui/__init__.py`](file:////home/kimo/Projects/active/train simulation/ui/__init__.py)
**Description:** Smart Rail UI Package.

---

## Module: [`ui/arabic.py`](file:////home/kimo/Projects/active/train simulation/ui/arabic.py)
**Description:** Arabic wording for the interface, keyed by the English text.

---

## Module: [`ui/controller.py`](file:////home/kimo/Projects/active/train simulation/ui/controller.py)
**Description:** Application state and actions, independent of any widget.

The window and its panels call these methods and redraw when the signals fire.

### Classes

#### `class Controller` (Line 20)
Owns the network, the trains and the simulation.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, cfg: ConfigManager, maps_dir: str)` | No docstring provided. |
| `editing` | `editing(self) -> bool` | True while no simulation is loaded, so the network and trains may change. |
| `state` | `state(self) -> str` | 'stopped', 'running' or 'paused'. |
| `shown` | `shown(self, station: str) -> str` | The station's name as the current language shows it. |
| `select_train` | `select_train(self, train_id: Optional[int]) -> None` | Highlights a train everywhere. |
| `can_undo` | `can_undo(self) -> bool` | True if there is an edit that can be taken back now. |
| `_remember` | `_remember(self) -> None` | Keeps a copy of the network and trains from before an edit. |
| `undo` | `undo(self) -> None` | Takes back the latest edit to the network or the trains. |
| `_adopt` | `_adopt(self, graph: RailwayGraph, trains: Dict[int, RouteConfig], name: str) -> None` | No docstring provided. |
| `map_names` | `map_names(self) -> List[str]` | Names of the saved maps. |
| `load_map` | `load_map(self, name: str) -> None` | Opens a saved map. |
| `_fleet` | `_fleet(self, graph: RailwayGraph, count: int, low: int, high: int) -> Dict[int, RouteConfig]` | No docstring provided. |
| `_too_long` | `_too_long(self, error: RoutesTooLong) -> None` | No docstring provided. |
| `random_map` | `random_map(self, count: int, low: int, high: int) -> bool` | Opens a generated network with random trains. |
| `random_trains` | `random_trains(self, count: int, low: int, high: int) -> bool` | Replaces the trains on this network with random ones. |
| `map_exists` | `map_exists(self, name: str) -> bool` | True if saving under this name would overwrite a map. |
| `save_map` | `save_map(self, name: str) -> bool` | Writes the network and trains to the maps folder. |
| `_network_edited` | `_network_edited(self, msg: str) -> None` | No docstring provided. |
| `add_station` | `add_station(self, name: str, x: float, y: float) -> bool` | Adds a station; names must be unique. |
| `add_track` | `add_track(self, a: str, b: str) -> bool` | Joins two stations that are not yet joined. |
| `delete_station` | `delete_station(self, name: str) -> None` | Removes a station and its tracks. |
| `delete_track` | `delete_track(self, a: str, b: str) -> None` | Removes one track section. |
| `next_train_id` | `next_train_id(self) -> int` | The lowest unused number from 101. |
| `save_train` | `save_train(self, train_id: int, stops: List[str], color: Tuple[int, int, int], delay_min: int, priority: int) -> bool` | Adds a train, or updates the one with this number. |
| `delete_train` | `delete_train(self, train_id: int) -> None` | Removes one train. |
| `clear_trains` | `clear_trains(self) -> None` | Removes every train. |
| `set_demand` | `set_demand(self, weights: Dict[str, float]) -> bool` | Sets how busy stations are. Only weights other than 1 are stored. |
| `apply_plan` | `apply_plan(self, trains: Dict[int, RouteConfig]) -> bool` | Replaces the trains with a planned service. |
| `set_algorithm` | `set_algorithm(self, name: str) -> None` | Chooses the scheduler for the next run. |
| `set_speed` | `set_speed(self, speed: float) -> None` | Sets simulated minutes per screen frame. |
| `play_pause` | `play_pause(self) -> None` | Starts, pauses or resumes. |
| `stop` | `stop(self) -> None` | Ends the run and returns to editing. |
| `advance_frame` | `advance_frame(self) -> bool` | Moves the simulation on by one screen frame. True if time passed. |

---

## Module: [`ui/demand_dialog.py`](file:////home/kimo/Projects/active/train simulation/ui/demand_dialog.py)
**Description:** Editing how busy each station is.

### Classes

#### `class DemandDialog` (Line 14)
One weight per station; a journey's demand is the product of its two ends.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, controller: Controller, parent)` | No docstring provided. |
| `equalise` | `equalise(self) -> None` | Sets every station to 1. |
| `apply` | `apply(self) -> None` | Stores the weights on the map. |

---

## Module: [`ui/dialogs.py`](file:////home/kimo/Projects/active/train simulation/ui/dialogs.py)
**Description:** Question and text prompts with buttons in the interface language.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `confirm` | `confirm(parent: QWidget, text: str) -> bool` | Asks a yes or no question. |
| `ask_text` | `ask_text(parent: QWidget, title: str, label: str, suggestion: str) -> Optional[str]` | Asks for a line of text; None if cancelled. |

---

## Module: [`ui/fleet_dialog.py`](file:////home/kimo/Projects/active/train simulation/ui/fleet_dialog.py)
**Description:** Asks how many random trains to make and how long their routes are.

### Classes

#### `class FleetDialog` (Line 11)
Three numbers: trains, fewest stations, most stations.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, most_trains: int, values: Tuple[int, int, int], note: str, parent)` | No docstring provided. |
| `values` | `values(self) -> Tuple[int, int, int]` | (trains, fewest stations, most stations). |

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `ask_fleet` | `ask_fleet(parent, most_trains: int, values: tuple, note: str) -> Optional[tuple]` | Shows the dialog; None if cancelled. |

---

## Module: [`ui/i18n.py`](file:////home/kimo/Projects/active/train simulation/ui/i18n.py)
**Description:** Interface language: English or Arabic.

Text is looked up by its English wording. Widgets given text through `bind`
keep the English in a property so `retranslate` can redo them when the language
changes; text built on the fly calls `tr` each time it is drawn.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `language` | `language() -> str` | 'en' or 'ar'. |
| `is_arabic` | `is_arabic() -> bool` | True in Arabic mode. |
| `tr` | `tr(text: str) -> str` | The text in the current language, with any {placeholders} filled in. |
| `arrow` | `arrow() -> str` | Points from one stop to the next in reading order. |
| `set_language` | `set_language(code: str, remember: bool) -> None` | Switches language and reading direction, optionally saving the choice. |
| `saved_language` | `saved_language(default: str) -> str` | The language chosen last time. |
| `bind` | `bind(widget: QWidget, setter: str, text: str) -> QWidget` | Sets translated text through a setter such as 'setText' and remembers it. |
| `retranslate` | `retranslate(root: QWidget) -> None` | Redoes every bound text under a widget. |
| `station_name` | `station_name(graph, name: str) -> str` | The station's Arabic name in Arabic mode, if it has one. |

---

## Module: [`ui/import_dialog.py`](file:////home/kimo/Projects/active/train simulation/ui/import_dialog.py)
**Description:** The import window: type a place, pick the right match, get its railway.

### Classes

#### `class ImportDialog` (Line 16)
Searches for a place and imports its railway without freezing the window.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, cfg: ConfigManager, maps_dir, parent)` | No docstring provided. |
| `run_in_background` | `run_in_background(self, work: Callable, done: Callable) -> None` | Runs work on another thread and hands its result to done on this one. |
| `_start` | `_start(self, note: str, work: Callable, done: Callable) -> None` | No docstring provided. |
| `_finish` | `_finish(self, done: Callable, result) -> None` | No docstring provided. |
| `_sync` | `_sync(self) -> None` | No docstring provided. |
| `search` | `search(self) -> None` | Looks the typed name up. |
| `_show_places` | `_show_places(self, places: list) -> None` | No docstring provided. |
| `start_import` | `start_import(self) -> None` | Downloads and converts the highlighted place. |
| `_imported` | `_imported(self, result) -> None` | No docstring provided. |

---

## Module: [`ui/live_panel.py`](file:////home/kimo/Projects/active/train simulation/ui/live_panel.py)
**Description:** The Live tab: what every train is doing, plus scheduler figures.

### Classes

#### `class LivePanel` (Line 17)
Status of the running trains.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, controller: Controller, parent: Optional[QWidget])` | No docstring provided. |
| `_picked` | `_picked(self, item, _previous) -> None` | No docstring provided. |
| `relabel` | `relabel(self) -> None` | Redraws wording after a language change. |
| `refresh` | `refresh(self) -> None` | Updates the figures and one row per train. |

---

## Module: [`ui/main_window.py`](file:////home/kimo/Projects/active/train simulation/ui/main_window.py)
**Description:** The main window: map tools on top, the map, a side panel, and playback controls.

### Classes

#### `class MainWindow` (Line 33)
Arranges the views and runs the frame timer.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, cfg: ConfigManager, maps_dir: str)` | No docstring provided. |
| `_bar` | `_bar(self, name: str) -> Tuple[QWidget, QHBoxLayout]` | No docstring provided. |
| `_top_bar` | `_top_bar(self) -> QWidget` | No docstring provided. |
| `_transport_bar` | `_transport_bar(self) -> QWidget` | No docstring provided. |
| `_shortcuts` | `_shortcuts(self) -> None` | No docstring provided. |
| `set_tool` | `set_tool(self, tool: str) -> None` | Chooses a map tool; editing tools need the simulation stopped. |
| `may_discard` | `may_discard(self) -> bool` | Asks before throwing away unsaved edits. |
| `open_map` | `open_map(self, name: str) -> None` | Opens the map picked in the list. |
| `random_map` | `random_map(self) -> None` | Replaces the map with a generated one. |
| `_ask_save_name` | `_ask_save_name(self) -> Optional[str]` | No docstring provided. |
| `save_map` | `save_map(self) -> None` | Saves under a chosen name, asking before overwriting. |
| `import_city` | `import_city(self) -> None` | Opens the import window and then the map it made. |
| `toggle_language` | `toggle_language(self) -> None` | Switches between English and Arabic and remembers the choice. |
| `_sync_language_button` | `_sync_language_button(self) -> None` | No docstring provided. |
| `plan_service` | `plan_service(self) -> None` | Opens the planner. |
| `edit_demand` | `edit_demand(self) -> None` | Opens the station demand editor. |
| `toggle_timeline` | `toggle_timeline(self) -> None` | Shows or hides the timeline. |
| `_station_clicked` | `_station_clicked(self, name: str) -> None` | No docstring provided. |
| `_speed_moved` | `_speed_moved(self, value: int) -> None` | No docstring provided. |
| `_sync_maps` | `_sync_maps(self) -> None` | No docstring provided. |
| `_sync_clock` | `_sync_clock(self) -> None` | No docstring provided. |
| `_sync_state` | `_sync_state(self) -> None` | No docstring provided. |
| `tick` | `tick(self) -> None` | One frame: advance time and redraw what moved. |
| `closeEvent` | `closeEvent(self, event) -> None` | No docstring provided. |

---

## Module: [`ui/map_paint.py`](file:////home/kimo/Projects/active/train simulation/ui/map_paint.py)
**Description:** How the map view draws itself: grid, tracks, stations, trains and selection.

### Classes

#### `class MapPainter` (Line 20)
Painting half of the map view, which supplies the state and `to_screen`.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `paintEvent` | `paintEvent(self, event) -> None` | No docstring provided. |
| `describe_picked` | `describe_picked(self) -> str` | A line about the selected station or track. |
| `route_edges` | `route_edges(self) -> list` | The sections the selected train travels. |
| `_paint_route` | `_paint_route(self, p: QPainter) -> None` | No docstring provided. |
| `_paint_grid` | `_paint_grid(self, p: QPainter) -> None` | No docstring provided. |
| `_paint_tracks` | `_paint_tracks(self, p: QPainter) -> None` | No docstring provided. |
| `_label` | `_label(self, p: QPainter, text: str, area: QRectF) -> None` | Draws outlined text in an area. |
| `label_areas` | `label_areas(self, metrics) -> dict` | Where each station name goes: below, beside or above its marker, clear of |
| `_paint_stations` | `_paint_stations(self, p: QPainter) -> None` | No docstring provided. |
| `_paint_trains` | `_paint_trains(self, p: QPainter) -> None` | No docstring provided. |

---

## Module: [`ui/map_view.py`](file:////home/kimo/Projects/active/train simulation/ui/map_view.py)
**Description:** The network canvas: draws stations, tracks and trains, and handles map editing.

Positions are in map units; markers and labels keep a fixed size on screen.

### Classes

#### `class MapView` (Line 20)
Interactive drawing of the railway.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, controller: Controller, parent: Optional[QWidget])` | No docstring provided. |
| `to_screen` | `to_screen(self, x: float, y: float) -> QPointF` | Map units to widget pixels. |
| `to_world` | `to_world(self, point: QPointF) -> Tuple[float, float]` | Widget pixels to map units. |
| `fit` | `fit(self) -> None` | Centres the whole network in the view. |
| `zoom` | `zoom(self, factor: float, around: Optional[QPointF]) -> None` | Scales the view, keeping the point under the cursor still. |
| `unpick` | `unpick(self) -> None` | Forgets the selected station or track. |
| `set_tool` | `set_tool(self, tool: str) -> None` | Chooses what a click does. |
| `show_message` | `show_message(self, text: str) -> None` | Shows a short notice over the map. |
| `refresh` | `refresh(self) -> None` | Forgets removed stations and redraws. |
| `_place_toast` | `_place_toast(self) -> None` | No docstring provided. |
| `station_at` | `station_at(self, point: QPointF) -> Optional[str]` | The station under a widget position. |
| `track_at` | `track_at(self, point: QPointF) -> Optional[Tuple[str, str]]` | The track section under a widget position. |
| `train_at` | `train_at(self, point: QPointF) -> Optional[int]` | The moving or waiting train under a widget position. |
| `_ask_station_name` | `_ask_station_name(self) -> Optional[str]` | No docstring provided. |
| `mousePressEvent` | `mousePressEvent(self, event) -> None` | No docstring provided. |
| `mouseMoveEvent` | `mouseMoveEvent(self, event) -> None` | No docstring provided. |
| `mouseReleaseEvent` | `mouseReleaseEvent(self, event) -> None` | No docstring provided. |
| `keyPressEvent` | `keyPressEvent(self, event) -> None` | No docstring provided. |
| `wheelEvent` | `wheelEvent(self, event) -> None` | No docstring provided. |
| `resizeEvent` | `resizeEvent(self, event) -> None` | No docstring provided. |
| `showEvent` | `showEvent(self, event) -> None` | No docstring provided. |

---

## Module: [`ui/plan_dialog.py`](file:////home/kimo/Projects/active/train simulation/ui/plan_dialog.py)
**Description:** The planning window: find lines and a timetable for a number of trains, compare
them with the current trains, then use or export them.

### Classes

#### `class PlanDialog` (Line 34)
Runs the planner on another thread so the window stays usable.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, controller: Controller, parent)` | No docstring provided. |
| `_sync` | `_sync(self) -> None` | No docstring provided. |
| `run_in_background` | `run_in_background(self, work: Callable) -> None` | Runs work on another thread and reports its result on this one. |
| `start` | `start(self) -> None` | Begins a search on a copy of the network. |
| `_finish` | `_finish(self, result) -> None` | No docstring provided. |
| `_show` | `_show(self, plan: Plan) -> None` | No docstring provided. |
| `use` | `use(self) -> None` | Puts the planned trains on the map. |
| `export` | `export(self) -> None` | Saves the day's timetable as CSV. |

---

## Module: [`ui/planner_panel.py`](file:////home/kimo/Projects/active/train simulation/ui/planner_panel.py)
**Description:** The planner tab: a control for every variable the planner depends on.

### Classes

#### `class PlannerPanel` (Line 15)
Edits take effect at once and are remembered.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, controller: Controller, open_planner: Callable[[], None], open_demand: Callable[[], None])` | No docstring provided. |
| `_field` | `_field(self, variable: variables.Variable)` | No docstring provided. |
| `sync` | `sync(self) -> None` | Shows the values now in use. |
| `_enable_groups` | `_enable_groups(self) -> None` | No docstring provided. |
| `_changed` | `_changed(self, section: str, key: str, value) -> None` | No docstring provided. |
| `_method_changed` | `_method_changed(self) -> None` | No docstring provided. |
| `reset` | `reset(self) -> None` | Returns every control to the configuration file's value. |
| `relabel` | `relabel(self) -> None` | Redoes the list entries after a language change. |

---

## Module: [`ui/theme.py`](file:////home/kimo/Projects/active/train simulation/ui/theme.py)
**Description:** Colours, fonts and the application style sheet, all taken from the configuration.

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `qcolor` | `qcolor(cfg: ConfigManager, name: str, alpha: int) -> QColor` | A configured colour, optionally translucent. |
| `stylesheet` | `stylesheet(cfg: ConfigManager) -> str` | The style sheet for every widget. |
| `apply_theme` | `apply_theme(app: QApplication, cfg: ConfigManager) -> None` | Styles the whole application. |

---

## Module: [`ui/timeline.py`](file:////home/kimo/Projects/active/train simulation/ui/timeline.py)
**Description:** The 24-hour timeline: when each track section is occupied, and by which train.

### Classes

#### `class TimelineCanvas` (Line 30)
Draws one row per track section.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, controller: Controller, parent: Optional[QWidget])` | No docstring provided. |
| `rebuild` | `rebuild(self) -> None` | Matches the rows to the network. |
| `x_of` | `x_of(self, seconds: float) -> float` | Horizontal position of a time of day. |
| `paintEvent` | `paintEvent(self, event) -> None` | No docstring provided. |
| `booking_at` | `booking_at(self, x: float, y: float) -> Optional[ScheduleEvent]` | The booking drawn under a point. |
| `mousePressEvent` | `mousePressEvent(self, event) -> None` | No docstring provided. |
| `describe` | `describe(self, x: float, y: float) -> str` | Text for the booking under a point, or an empty string. |
| `event` | `event(self, event) -> bool` | No docstring provided. |

#### `class Timeline` (Line 125)
Scrollable timeline.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, controller: Controller, parent: Optional[QWidget])` | No docstring provided. |

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `clock_text` | `clock_text(seconds: int) -> str` | HH:MM within the day. |
| `day_pieces` | `day_pieces(event: ScheduleEvent) -> List[Tuple[int, int]]` | The event's span within one day; a run over midnight gives two pieces. |

---

## Module: [`ui/train_panel.py`](file:////home/kimo/Projects/active/train simulation/ui/train_panel.py)
**Description:** The Trains tab: the list of trains and the form that adds or edits one.

### Classes

#### `class TrainPanel` (Line 41)
Lists trains and edits the selected one.

| Method | Signature | Description |
| :--- | :--- | :--- |
| `__init__` | `__init__(self, controller: Controller, parent: Optional[QWidget])` | No docstring provided. |
| `refresh` | `refresh(self) -> None` | Rebuilds the list of trains. |
| `refresh_stations` | `refresh_stations(self) -> None` | Offers the stations of the current network. |
| `_picked` | `_picked(self, item, _previous) -> None` | No docstring provided. |
| `_follow_selection` | `_follow_selection(self) -> None` | No docstring provided. |
| `show_train` | `show_train(self, tid: int) -> None` | Fills the form from a train. |
| `new_train` | `new_train(self) -> None` | Empties the form ready for another train. |
| `set_color` | `set_color(self, rgb: Tuple[int, int, int]) -> None` | Chooses the train's colour. |
| `pick_color` | `pick_color(self) -> None` | Opens the system colour picker. |
| `add_stop` | `add_stop(self, name: str) -> None` | Appends a station to the route. |
| `remove_stop` | `remove_stop(self) -> None` | Removes the highlighted stop, or the last one. |
| `_append` | `_append(self, name: str) -> None` | No docstring provided. |
| `relabel` | `relabel(self) -> None` | Redraws names and wording after a language change, keeping the form. |
| `route` | `route(self) -> list` | The stops in the form. |
| `save` | `save(self) -> None` | Adds or updates the train. |
| `delete` | `delete(self) -> None` | Deletes the train in the form. |
| `_ask_fleet` | `_ask_fleet(self, note: str) -> Optional[tuple]` | No docstring provided. |
| `random_fleet` | `random_fleet(self) -> None` | Asks for the numbers and replaces the trains. |
| `clear_all` | `clear_all(self) -> None` | Deletes every train after asking. |
| `_lock` | `_lock(self) -> None` | No docstring provided. |

### Standalone Functions

| Function | Signature | Description |
| :--- | :--- | :--- |
| `dot_icon` | `dot_icon(rgb: Tuple[int, int, int], size: int) -> QIcon` | A filled circle used to identify a train. |
| `button` | `button(text: str, action, name: str, tip: str) -> QPushButton` | A push button wired to an action. |

---
