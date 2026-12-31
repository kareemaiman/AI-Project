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

CHANGE_PENALTY = 300.0  # Seconds a change of train feels like, on top of the wait
UNSERVED = 72 * 3600.0  # A journey no line makes possible: worse than any that is
TINY = 1e-6


@dataclass
class Service:
    """One direction of one line, with the times passengers see."""
    stops: List[str]
    waits: List[float]  # Expected wait at each stop except the last
    rides: List[float]  # Seconds from leaving each stop to leaving the next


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


def stations_of(graph: RailwayGraph) -> List[str]:
    """Places passengers travel between."""
    return [n for n in graph.cached_pos if n not in graph.junctions]


class Demand:
    """Stations and how much travel starts and ends at each."""

    def __init__(self, graph: RailwayGraph, sample: Optional[Sequence[int]] = None):
        self.stations = stations_of(graph)
        self.index = {name: i for i, name in enumerate(self.stations)}
        self.weights = np.array([graph.demand.get(n, 1.0) for n in self.stations], dtype=float)
        self.origins = list(sample) if sample is not None else list(range(len(self.stations)))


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
    result = dijkstra(matrix, indices=origins, return_predecessors=detail)
    distance, previous = result if detail else (result, None)
    distance = distance[:, :n] - penalty  # The first boarding is not a change
    weight = np.outer(demand.weights[origins], demand.weights)
    for row, origin in enumerate(origins):
        weight[row, origin] = 0
    reachable = np.isfinite(distance) & (weight > 0)
    total = weight.sum()
    cost = (np.where(reachable, distance, 0) * weight).sum() + unserved * (total - weight[reachable].sum())
    served_weight = weight[reachable].sum()
    wait = ride = changes = longest = 0.0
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
    return Score(cost / total, wait + ride, wait, ride, changes, served_weight / total, longest)
