"""
First-Fit Deconfliction Algorithm.

Books each train, in list order, on the earliest journey that fits around the trains
already booked, retrying departures in one-minute steps. It does not move earlier
trains; see analysis/optimiser.py for a search that changes the booking order.
"""

from typing import List, Tuple
from algorithms.base import BaseScheduler
from core.models import RailwayGraph, ScheduleEvent


class FirstFitScheduler(BaseScheduler):
    """First-come-first-served booking of the earliest feasible journey."""

    def __init__(self, graph: RailwayGraph, safety_margin: float = 180.0):
        """Initializes the solver with its headway."""
        super().__init__(graph, safety_margin)

    def schedule_route(
        self,
        train_id: int,
        stops: List[str],
        color: Tuple[int, int, int],
        start_time: int,
        priority: int = 2
    ) -> Tuple[List[ScheduleEvent], int, float]:
        """
        Books the first journey satisfying all spacing and platform constraints.

        Returns:
            Tuple[List[ScheduleEvent], int, float]: (Events, rejected attempts, latency ms)
        """
        legs = [[path] for path in self.resolve_paths(stops, train_id)]
        return self.book_journey(train_id, stops, legs, color, start_time, 60, self.table.safety_margin)
