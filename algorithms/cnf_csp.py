"""
Constraint Satisfaction Problem (CSP / CNF) Deconfliction Algorithm.

Models track reservations as temporal constraint intervals (disjunctive clauses)
and solves for the earliest feasible time-slot satisfying headway safety clauses.
"""

from typing import List, Tuple
from algorithms.base import BaseScheduler
from core.models import RailwayGraph, ScheduleEvent


class CSPScheduler(BaseScheduler):
    """Constraint satisfaction lookahead scheduler evaluating sequential block clauses."""

    def __init__(self, graph: RailwayGraph, safety_margin: float = 180.0):
        """Initializes CSP solver with safety headway."""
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
            Tuple[List[ScheduleEvent], int, float]: (Events, Conflicts avoided count, Latency in ms)
        """
        legs = [[path] for path in self.resolve_paths(stops)]
        return self.book_journey(train_id, legs, color, start_time, 60, self.table.safety_margin)
