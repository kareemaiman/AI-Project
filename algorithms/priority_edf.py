"""
Priority Earliest Deadline First (Priority EDF) Deconfliction Algorithm.

Schedules trains based on service tier (1=Express, 2=Standard, 3=Freight).
Higher priority tiers book track first and are allocated tighter headway windows and smaller backoff steps.
"""

from typing import List, Tuple
from algorithms.base import BaseScheduler
from core.models import RailwayGraph, RouteConfig, ScheduleEvent


class PriorityEDFScheduler(BaseScheduler):
    """Tier-aware priority scheduler minimizing high-priority passenger train delays."""

    def __init__(self, graph: RailwayGraph, safety_margin: float = 180.0):
        """Initializes Priority EDF solver."""
        super().__init__(graph, safety_margin)

    @property
    def min_headway(self) -> float:
        """Express trains may follow slightly closer than the standard safety margin."""
        return max(60.0, self.table.safety_margin - 30.0)

    def preference(self, configs: List[RouteConfig]) -> List[RouteConfig]:
        """Orders trains by service tier, then by earliest departure."""
        return sorted(configs, key=lambda c: (c.priority, c.start_delay))

    def schedule_route(
        self,
        train_id: int,
        stops: List[str],
        color: Tuple[int, int, int],
        start_time: int,
        priority: int = 2
    ) -> Tuple[List[ScheduleEvent], int, float]:
        """
        Schedules train route with tier-adjusted search step and safety buffers.

        Args:
            train_id: Unique train identifier.
            stops: Route stops sequence.
            color: Train RGB color.
            start_time: Earliest departure tick.
            priority: 1 (Express), 2 (Standard), 3 (Freight).

        Returns:
            Tuple[List[ScheduleEvent], int, float]: (Events, Conflicts avoided, Execution time in ms)
        """
        # Dynamic search step based on priority
        step = 30 if priority == 1 else (60 if priority == 2 else 120)
        margin = self.min_headway if priority == 1 else max(60.0, self.table.safety_margin)
        legs = [[path] for path in self.resolve_paths(stops, train_id)]
        return self.book_journey(train_id, stops, legs, color, start_time, step, margin)
