"""
The standard transit network design problem, solved with the planner's search.

A fixed number of routes is chosen to minimise the average journey: time on
board plus a fixed penalty per change. There is no waiting, stopping or
capacity, which is how published results on benchmarks such as Mandl's are
measured. Times are in seconds.
"""

import random
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Sequence
import networkx as nx
import numpy as np
from analysis.lines import Line
from analysis.planner import Search
from analysis.routes import alternatives
from analysis.service_model import Demand, Service, score
from core.config_manager import ConfigManager

TRANSFER_PENALTY = 300.0


class Instance(NamedTuple):
    """Streets with their driving times, and trips between every pair of stops."""
    streets: nx.Graph  # Nodes named "0".."n-1", edge attribute "weight"
    trips: np.ndarray


def instance(times: Sequence[Sequence[float]], trips: Sequence[Sequence[float]]) -> Instance:
    """From square matrices in seconds; a time of 0 or infinity means no street."""
    n = len(trips)
    streets = nx.Graph()
    streets.add_nodes_from(str(i) for i in range(n))
    for i in range(n):
        for j in range(i + 1, n):
            if 0 < times[i][j] < float("inf"):
                streets.add_edge(str(i), str(j), weight=float(times[i][j]))
    return Instance(streets, np.array(trips, dtype=float))


class _Demand(Demand):
    def __init__(self, data: Instance):
        self.stations = [str(i) for i in range(len(data.trips))]
        self.index = {name: i for i, name in enumerate(self.stations)}
        self.weights = data.trips.sum(axis=1)
        self.origins = list(range(len(self.stations)))
        self.matrix = data.trips


class _Timing:
    """Driving times only: no stops, turnarounds or signalling."""

    def __init__(self, streets: nx.Graph):
        self.streets = streets

    def one_way(self, stops) -> float:
        """Seconds from the first stop to the last."""
        return sum(self.streets.edges[a, b]["weight"] for a, b in zip(stops, stops[1:]))

    def headway(self, line: Line) -> float:
        """Only used to share out spare trains."""
        return 2 * self.one_way(line.stops) / line.trains

    def services(self, line: Line) -> List[Service]:
        """Both directions, with no waiting."""
        result = []
        for stops in (list(line.stops), list(line.stops)[::-1]):
            rides = [self.streets.edges[a, b]["weight"] for a, b in zip(stops, stops[1:])]
            result.append(Service(stops, [0.0] * len(rides), rides))
        return result

    def overload(self, lines: List[Line]) -> float:
        """Streets never fill up in this problem."""
        return 0.0


def route_pool(streets: nx.Graph, shortest_only: bool, fewest: int, most: int,
               choices: int = 1, max_detour: float = 1.5) -> List[tuple]:
    """
    Routes the search may choose from.

    With shortest_only, the `choices` quickest paths between each pair, as the
    planner offers them; otherwise every path without loops.
    """
    nodes = list(streets.nodes)
    found = []
    for i, a in enumerate(nodes):
        for b in nodes[i + 1:]:
            if not nx.has_path(streets, a, b):
                continue
            paths = (alternatives(streets, a, b, choices, max_detour) if shortest_only
                     else nx.all_simple_paths(streets, a, b, cutoff=most - 1))
            found += [tuple(p) for p in paths if fewest <= len(p) <= most]
    return found


class RouteSearch(Search):
    """The planner's search with benchmark rules. Each "train" stands for one route."""

    def __init__(self, data: Instance, cfg: ConfigManager, seed: int, shortest_only: bool = True,
                 fewest: int = 2, most: int = 8):
        self.settings = dict(cfg.data["planner"], seed=seed)
        self.rng = random.Random(seed)
        self.timing = _Timing(data.streets)
        self.demand = _Demand(data)
        self.candidates = route_pool(data.streets, shortest_only, fewest, most,
                                     self.settings["route_choices"], self.settings["max_detour"])
        self.best: list = []
        self.rated = 0

    def cost(self, lines: tuple) -> float:
        """Average journey with the change penalty; impossible trips cost a day."""
        services = [s for line in lines for s in self.timing.services(line)]
        value = score(self.demand, services, penalty=TRANSFER_PENALTY, unserved=86400.0).cost
        self.rated += 1
        keep = self.settings["finalists"]
        if len(self.best) < keep or value < self.best[-1][0]:
            if all(set(lines) != set(other) for _, other in self.best):
                self.best = sorted(self.best + [(value, lines)], key=lambda x: x[0])[:keep]
        return value


class Result(NamedTuple):
    """The published measures for a route set."""
    journey: float  # Average seconds, including the change penalty
    direct: float  # Percent of trips with no change
    one: float
    two: float
    unserved: float  # Percent needing three or more changes, or impossible
    total_route: float  # Sum of one-way route times


def evaluate(data: Instance, routes: Sequence[tuple]) -> Result:
    """
    Rates a route set independently of the search's own arithmetic.

    As published, trips needing more than two changes count as unserved and are
    left out of the average.
    """
    graph = nx.DiGraph()
    for r, route in enumerate(routes):
        for a, b in zip(route, route[1:]):
            seconds = data.streets.edges[a, b]["weight"]
            graph.add_edge((r, a), (r, b), weight=seconds)
            graph.add_edge((r, b), (r, a), weight=seconds)
        for stop in route:
            graph.add_edge(("from", stop), (r, stop), weight=TRANSFER_PENALTY)
            graph.add_edge((r, stop), ("to", stop), weight=0.0)
            graph.add_edge((r, stop), ("change", stop), weight=0.0)
            graph.add_edge(("change", stop), (r, stop), weight=TRANSFER_PENALTY)
    shares: Dict[int, float] = {0: 0.0, 1: 0.0, 2: 0.0}
    time_sum = served = 0.0
    total = data.trips.sum() - np.trace(data.trips)
    for i in range(len(data.trips)):
        source = ("from", str(i))
        if source not in graph:
            continue
        lengths, paths = nx.single_source_dijkstra(graph, source)
        for j in range(len(data.trips)):
            target = ("to", str(j))
            trips = data.trips[i][j]
            if i == j or not trips or target not in lengths:
                continue
            boardings = sum(a[0] in ("from", "change") for a in paths[target])
            if boardings <= 3:
                shares[boardings - 1] += trips
                time_sum += trips * (lengths[target] - TRANSFER_PENALTY)
                served += trips
    percent = [100 * shares[k] / total for k in range(3)]
    length = sum(_Timing(data.streets).one_way(route) for route in routes)
    return Result(time_sum / served if served else float("inf"), *percent,
                  max(0.0, 100 - sum(percent)), length)


def solve(data: Instance, cfg: ConfigManager, routes: int, seconds: float, seed: int,
          shortest_only: bool, method: Optional[str] = None) -> List[tuple]:
    """The best route set one search finds."""
    search = RouteSearch(data, cfg, seed, shortest_only)
    if method:
        search.settings["method"] = method
    plans = search.search(routes, seconds)
    return [line.stops for line in plans[0]]


def read_matrix(path) -> List[List[float]]:
    """A square matrix of whitespace-separated numbers, one row per non-blank line."""
    rows = [[float(x) for x in line.split()]
            for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows or any(len(row) != len(rows) for row in rows):
        raise ValueError(f"{path} is not a square matrix.")
    return rows


def load(folder, name: str = "Mandl") -> Instance:
    """Reads <name>TravelTimes.txt (minutes) and <name>Demand.txt from a folder."""
    times = read_matrix(Path(folder) / f"{name}TravelTimes.txt")
    trips = read_matrix(Path(folder) / f"{name}Demand.txt")
    if len(times) != len(trips):
        raise ValueError("The two files describe different numbers of stops.")
    return instance([[60 * x for x in row] for row in times], trips)
