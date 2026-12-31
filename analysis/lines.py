"""
Lines: which stations a group of shuttling trains calls at, and how long it takes.
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple
import math
import networkx as nx
from core.config_manager import ConfigManager
from core.models import RailwayGraph
from analysis.service_model import Service


@dataclass(frozen=True)
class Line:
    """Stations called at, in order, and the number of trains on it."""
    stops: Tuple[str, ...]
    trains: int


class Timing:
    """Run times over a network, for lines that call at every station they pass."""

    def __init__(self, graph: RailwayGraph, cfg: ConfigManager):
        self.graph = graph
        self.busy_limit = cfg.get("planner", "busy_limit", 0.8)  # Above this a section is jammed
        self.dwell = cfg.get("simulation", "station_dwell_seconds", 120)
        self.layover = cfg.get("disruption", "min_turnaround_seconds", 600)
        self.margin = cfg.get("simulation", "default_safety_margin_seconds", 180)
        self.accel = cfg.get("simulation", "default_acceleration_ms2", 0.5)
        self.brake = cfg.get("simulation", "default_braking_ms2", 0.5)
        self.allowance = cfg.get("simulation", "recovery_allowance_fraction", 0.07)
        self._hops: Dict[tuple, tuple] = {}

    def path(self, a: str, b: str) -> List[str]:
        """The quickest way from one place to another, junctions included."""
        return nx.shortest_path(self.graph.graph, a, b, weight="weight")

    def hop(self, a: str, b: str) -> Tuple[float, list]:
        """Seconds from rest at a to rest at b, and (section, seconds) along the way."""
        if (a, b) not in self._hops:
            path, sections = self.path(a, b), []
            for i, (u, v) in enumerate(zip(path, path[1:])):
                seconds = self.graph.run_time(u, v, None, self.accel if i == 0 else None,
                                              self.brake if i + 2 == len(path) else None)
                sections.append(((u, v), math.ceil(seconds * (1 + self.allowance))))
            self._hops[(a, b)] = (sum(s for _, s in sections), sections)
        return self._hops[(a, b)]

    def one_way(self, stops) -> float:
        """Seconds from the first stop to the last."""
        return sum(self.hop(a, b)[0] for a, b in zip(stops, stops[1:])) + self.dwell * (len(stops) - 2)

    def headway(self, line: Line) -> float:
        """Seconds between trains in each direction."""
        return 2 * (self.one_way(line.stops) + self.layover) / line.trains

    def services(self, line: Line) -> List[Service]:
        """Both directions as passengers see them, assuming no train is held up."""
        gap = self.headway(line)
        result = []
        for stops in (list(line.stops), list(line.stops)[::-1]):
            rides = [self.hop(a, b)[0] + self.dwell for a, b in zip(stops, stops[1:])]
            result.append(Service(stops, [gap / 2] * len(rides), rides))
        return result

    def overload(self, lines: List[Line]) -> float:
        """
        How far sections are asked to carry more trains than they can.

        On single track, trains both ways take turns over the whole section.
        """
        load: Dict[frozenset, float] = {}
        for line in lines:
            gap = self.headway(line)
            for a, b in zip(line.stops, line.stops[1:]):
                for (u, v), seconds in self.hop(a, b)[1]:
                    tracks = self.graph.graph.edges[u, v]["tracks"]
                    busy = 2 * (seconds + self.margin) if tracks == 1 else self.margin
                    load[frozenset((u, v))] = load.get(frozenset((u, v)), 0.0) + busy / gap
        return sum(max(0.0, x - self.busy_limit) for x in load.values())
