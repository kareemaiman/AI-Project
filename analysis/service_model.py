"""
Passenger journey times over a set of train lines.

A line is a list of stations its trains call at, served in both directions. A
passenger waits for a train, rides, and may change lines; the expected wait is
half the gap between trains. Demand between two stations is the product of their
weights (1 unless the map says otherwise).
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from core.models import RailwayGraph
from analysis.crowding import crowding, node_flows

CHANGE_PENALTY = 300.0  # Seconds a change of train feels like, on top of the wait
UNSERVED = 72 * 3600.0  # A journey no line makes possible: worse than any that is
TINY = 1e-6
DAY = 86400.0


@dataclass
class Service:
    """One direction of one line, with the times passengers see."""
    stops: List[str]
    waits: List[float]  # Expected wait at each stop except the last
    rides: List[float]  # Seconds from leaving each stop to leaving the next
    per_day: float = 0.0  # Trains a day; 0: worked out from the first wait


@dataclass
class Score:
    """Averages over all journeys, in seconds."""
    cost: float  # What the search minimises: includes penalties for changes and gaps
    journey: float  # Waiting plus riding, over journeys that are possible
    wait: float
    ride: float
    changes: float  # Changes of train per journey
    served: float  # Share of journeys that are possible, 0 to 1
    longest: float  # Longest possible journey
    left: float = 0.0  # Share of passengers who do not fit, 0 to 1
    busiest: float = 0.0  # Riders on the fullest section per seat; 0 if not counted


def stations_of(graph: RailwayGraph) -> List[str]:
    """Places passengers travel between."""
    return [n for n in graph.cached_pos if n not in graph.junctions]


class Demand:
    """Stations and how much travel starts and ends at each."""

    daily = 0.0  # Passengers a day; 0 means trains never fill
    capacity = 1000.0  # Passengers a train holds
    peak = 1.0  # Busiest hour's demand compared with the average hour
    left_behind = 7200.0  # Seconds a passenger who does not fit is taken to lose

    def __init__(self, graph: RailwayGraph, sample: Optional[Sequence[int]] = None,
                 settings: Optional[dict] = None):
        if settings:
            self.daily = float(settings["daily_passengers"])
            self.capacity = float(settings["train_capacity"])
            self.peak = float(settings["peak_factor"])
            self.left_behind = 60.0 * settings["left_behind_minutes"]
        self.stations = stations_of(graph)
        self.index = {name: i for i, name in enumerate(self.stations)}
        self.weights = np.array([graph.demand.get(n, 1.0) for n in self.stations], dtype=float)
        self.origins = list(sample) if sample is not None else list(range(len(self.stations)))
        self.matrix: Optional[np.ndarray] = None  # Trips between each pair, replacing the weights


def _network(demand: Demand, services: List[Service], penalty: float):
    """The journey graph: station nodes first, then one node per stop of each service."""
    rows, cols, costs, kinds = [], [], [], []
    node = len(demand.stations)

    def edge(a, b, cost, wait, ride, boarding):
        rows.append(a)
        cols.append(b)
        costs.append(max(TINY, cost))
        kinds.append((wait, ride, boarding))

    for service in services:
        for i, stop in enumerate(service.stops):
            here, station = node + i, demand.index.get(stop)
            if station is None:
                continue
            if i < len(service.waits):  # Board; the dwell at each later stop is inside its ride
                edge(station, here, service.waits[i] + penalty, service.waits[i], 0.0, 1)
            if i:
                edge(here, station, TINY, 0.0, 0.0, 0)
        for i, ride in enumerate(service.rides):
            edge(node + i, node + i + 1, ride, 0.0, ride, 0)
        node += len(service.stops)
    matrix = csr_matrix((costs, (rows, cols)), shape=(node, node))
    return matrix, {(a, b): k for a, b, k in zip(rows, cols, kinds)}


def score(demand: Demand, services: List[Service], detail: bool = False,
          penalty: float = CHANGE_PENALTY, unserved: float = UNSERVED) -> Score:
    """
    Rates a set of services. With detail, also splits journeys into waiting,
    riding and changes, which is slower.
    """
    n = len(demand.stations)
    if n < 2:
        return Score(0, 0, 0, 0, 0, 1, 0)
    matrix, kinds = _network(demand, services, penalty)
    origins = demand.origins
    full = demand.daily > 0
    result = dijkstra(matrix, indices=origins, return_predecessors=detail or full)
    distance, previous = result if detail or full else (result, None)
    paths = distance
    distance = distance[:, :n] - penalty  # The first boarding is not a change
    if demand.matrix is None:
        weight = np.outer(demand.weights[origins], demand.weights)
    else:
        weight = np.array(demand.matrix[origins], dtype=float)
    for row, origin in enumerate(origins):
        weight[row, origin] = 0
    reachable = np.isfinite(distance) & (weight > 0)
    total = weight.sum()
    cost = (np.where(reachable, distance, 0) * weight).sum() + unserved * (total - weight[reachable].sum())
    served_weight = weight[reachable].sum()
    wait = ride = changes = longest = left = busiest = 0.0
    if full and total:
        flow = node_flows(paths, previous, np.where(reachable, weight, 0) * (demand.daily / total))
        spans, node = [], n
        for service in services:
            per_day = service.per_day or (DAY / (2 * service.waits[0]) if service.waits else 0)
            spans.append((node, len(service.stops), per_day * demand.capacity))
            node += len(service.stops)
        turned_away, busiest = crowding(flow, previous, spans, demand.peak)
        left = min(1.0, turned_away / demand.daily)
    if detail and served_weight:
        for row, origin in enumerate(origins):
            parts: Dict[int, Tuple[float, float, int]] = {origin: (0.0, 0.0, 0)}
            for target in np.nonzero(reachable[row])[0]:
                trail, at = [], int(target)
                while at not in parts:
                    trail.append(at)
                    at = int(previous[row, at])
                for step in reversed(trail):
                    w, r, b = kinds[(at, step)]
                    parts[step] = (parts[at][0] + w, parts[at][1] + r, parts[at][2] + b)
                    at = step
                w, r, b = parts[int(target)]
                share = weight[row, target]
                wait, ride, changes = wait + w * share, ride + r * share, changes + (b - 1) * share
                longest = max(longest, w + r)
        wait, ride, changes = wait / served_weight, ride / served_weight, changes / served_weight
    return Score(cost / total + left * demand.left_behind, wait + ride, wait, ride, changes,
                 served_weight / total, longest, left, busiest)
