"""
Dynamic Re-routing & Multi-Path Deconfliction Algorithm.

Explores alternative physical track corridors when primary shortest-path tracks
experience severe congestion, dynamically load-balancing the railway network.
"""

import itertools
from typing import List, Tuple
import networkx as nx
from algorithms.base import BaseScheduler
from core.models import RailwayGraph, ScheduleEvent


class DynamicRerouteScheduler(BaseScheduler):
    """Dynamic multi-path scheduler exploring k-shortest alternative track routes."""

    def __init__(self, graph: RailwayGraph, safety_margin: float = 180.0, k_paths: int = 3):
        """Initializes dynamic reroute scheduler."""
        super().__init__(graph, safety_margin)
        self.k_paths = k_paths

    def _get_k_shortest_paths(self, start: str, end: str) -> List[List[str]]:
        """Returns up to k shortest distinct physical paths between start and end."""
        if start not in self.graph.graph or end not in self.graph.graph:
            return []
        try:
            generator = nx.shortest_simple_paths(self.graph.graph, source=start, target=end, weight='weight')
            return list(itertools.islice(generator, self.k_paths))
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return []

    def schedule_route(
        self,
        train_id: int,
        stops: List[str],
        color: Tuple[int, int, int],
        start_time: int,
        priority: int = 2
    ) -> Tuple[List[ScheduleEvent], int, float]:
        """
        Searches all candidate paths together and books the earliest arrival.

        Returns:
            Tuple[List[ScheduleEvent], int, float]: (Events, Conflicts avoided count, Latency in ms)
        """
        legs = [self._get_k_shortest_paths(a, b) for a, b in zip(stops, stops[1:])]
        if not all(legs):
            return ([], 0, 0.0)
        return self.book_journey(train_id, legs, color, start_time, 60, self.table.safety_margin)
