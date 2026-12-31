"""
Random trains for any network.

A route is the quickest path between two stations, and every station along it is
a stop, so "stations on a route" is exactly what the train calls at. Junctions
are passed through and not counted.
"""

import random
from typing import Dict, List, Optional, Sequence, Tuple
import networkx as nx
from core.models import RailwayGraph, RouteConfig


class RoutesTooLong(ValueError):
    """No route in the network has as many stations as asked for."""

    def __init__(self, longest: int):
        super().__init__(f"The longest route has {longest} stations.")
        self.longest = longest  # 0 if no two stations are joined


def _routes_from(graph: RailwayGraph, start: str) -> List[List[str]]:
    """The stations along the quickest path from start to every other station."""
    paths = nx.single_source_dijkstra_path(graph.graph, start, weight="weight")
    return [
        [n for n in path if n not in graph.junctions]
        for end, path in paths.items() if end != start and end not in graph.junctions
    ]


def _pick_route(graph: RailwayGraph, starts: List[str], low: int, high: int) -> Tuple[Optional[list], int]:
    """A random route within the limits, or None and the longest one seen."""
    longest = 0
    for start in random.sample(starts, len(starts)):
        routes = _routes_from(graph, start)
        longest = max([longest, *map(len, routes)])
        fitting = [r for r in routes if low <= len(r) <= high]
        if fitting:
            return random.choice(fitting), longest
    return None, longest


def generate_random_trains(
    graph: RailwayGraph, count: int = 6, min_stops: int = 2, max_stops: int = 5,
    colors: Optional[Sequence[tuple]] = None, first_id: int = 1
) -> Dict[int, RouteConfig]:
    """
    Makes trains with random routes, priorities and departure times.

    Args:
        count: Number of trains.
        min_stops, max_stops: Fewest and most stations on each route.
        colors: Colours to cycle through; generated if not given.
        first_id: Number of the first train.

    Raises:
        RoutesTooLong: The network is too small for min_stops.
    """
    starts = [n for n in graph.cached_pos if n not in graph.junctions]
    if len(starts) < 2 or count < 1:
        return {}
    low = max(2, min_stops)
    high = max(low, max_stops)
    gap = min(20, 360 // count) * 60  # Departures spread over at most six hours
    configs: Dict[int, RouteConfig] = {}
    for i in range(count):
        route, longest = _pick_route(graph, starts, low, high)
        if route is None:
            raise RoutesTooLong(longest)
        tid = first_id + i
        color = colors[i % len(colors)] if colors else (
            (tid * 55 + 30) % 255, (tid * 85 + 70) % 255, (tid * 125 + 50) % 255)
        priority = random.choices((1, 2, 3), weights=(3, 5, 2))[0]
        configs[tid] = RouteConfig(tid, route, color, start_delay=i * gap, priority=priority)
    return configs
