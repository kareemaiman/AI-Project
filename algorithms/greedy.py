"""
Greedy Earliest-Deadline Scheduling Algorithm.

Assigns earliest possible track reservations per leg, pushing departure forward
iteratively by fixed-step delays upon detecting contention.
"""

from typing import List, Tuple
from algorithms.base import BaseScheduler
from core.models import RailwayGraph, ScheduleEvent


class GreedyScheduler(BaseScheduler):
    """Greedy incremental reservation deconfliction algorithm."""

    def __init__(self, graph: RailwayGraph, safety_margin: float = 180.0, step_delay: int = 120):
        """Initializes Greedy scheduler with configurable backoff step."""
        super().__init__(graph, safety_margin)
        self.step_delay = step_delay

    def schedule_route(
        self,
        train_id: int,
        stops: List[str],
        color: Tuple[int, int, int],
        start_time: int,
        priority: int = 2
    ) -> Tuple[List[ScheduleEvent], int, float]:
        """
        Books the earliest journey, retrying departures in coarse steps.

        Returns:
            Tuple[List[ScheduleEvent], int, float]: (Events, Conflicts avoided count, Latency in ms)
        """
        legs = [[path] for path in self.resolve_paths(stops, train_id)]
        return self.book_journey(train_id, stops, legs, color, start_time, self.step_delay, self.table.safety_margin)
