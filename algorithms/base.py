"""
Smart Rail Base Scheduler.

The abstract interface shared by all deconfliction solvers, and the booking of a
whole journey into the reservation table.
"""

import math
import time
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple
from algorithms.dijkstra import dijkstra_path
from algorithms.reservation import ReservationTable
from algorithms.route_search import Call, search_journey
from core.models import RailwayGraph, RouteConfig, ScheduleEvent

__all__ = ["BaseScheduler", "ReservationTable"]


class BaseScheduler(ABC):
    """Abstract base class for all multi-train scheduling and deconfliction algorithms."""

    default_platforms = 2  # Overridden from config by the engine
    dwell = 120  # Seconds
    acceleration = 0.5  # m/s², for trains that do not set their own
    braking = 0.5
    allowance = 0.0  # Recovery margin added to run times, as a fraction

    def __init__(self, graph: RailwayGraph, safety_margin: float = 180.0):
        """Initializes scheduler with reference graph model and reservation table."""
        self.graph = graph
        self.table = ReservationTable(safety_margin)
        self.profiles: Dict[int, RouteConfig] = {}  # Per-train performance and timetable
        self.arrivals: Dict[Tuple[int, str], int] = {}  # First booked arrival, for connections
        self._paths: Dict[tuple, list] = {}
        self._load_closures()

    def _load_closures(self) -> None:
        """Books the network's planned closures into the table."""
        for _, key, start, end in self.graph.closures:
            self.table.close(key, start, end)

    def reset(self) -> None:
        """Clears all bookings and cached routes, keeping planned closures."""
        self.table.reset()
        self.arrivals.clear()
        self._paths.clear()
        self._load_closures()

    def cleanup_old_reservations(self, current_time: int) -> None:
        """Purges expired reservations from table."""
        self.table.cleanup_old(current_time)

    @property
    def min_headway(self) -> float:
        """Smallest gap this solver intends to leave between trains."""
        return self.table.safety_margin

    def preference(self, configs: List[RouteConfig]) -> List[RouteConfig]:
        """Which trains should book first. Defaults to first-come-first-served."""
        return list(configs)

    def planning_order(self, configs: List[RouteConfig]) -> List[RouteConfig]:
        """The solver's preference, adjusted so feeder trains are booked before connections."""
        pending = self.preference(configs)
        waiting_on = {c.train_id for c in pending}
        ordered: List[RouteConfig] = []
        while pending:
            index = next((
                i for i, c in enumerate(pending)
                if not any(x["from_train"] in waiting_on - {c.train_id} for x in c.connections)
            ), 0)  # A circular connection cannot be honoured; book it anyway
            cfg = pending.pop(index)
            waiting_on.discard(cfg.train_id)
            ordered.append(cfg)
        return ordered

    def max_speed(self, train_id: int) -> Optional[float]:
        """Top speed of a train, or None if only the tracks limit it."""
        profile = self.profiles.get(train_id)
        return profile.max_speed_kmh if profile else None

    def resolve_paths(self, stops: List[str], train_id: Optional[int] = None) -> List[List[str]]:
        """
        Finds the shortest path for every leg before anything is booked.

        Returns:
            List[List[str]]: One path per leg, or an empty list if any leg is unreachable.
        """
        speed = self.max_speed(train_id)
        paths = []
        for a, b in zip(stops, stops[1:]):
            if (a, b, speed) not in self._paths:
                self._paths[(a, b, speed)] = dijkstra_path(self.graph, a, b, speed)
            paths.append(self._paths[(a, b, speed)])
        return paths if all(paths) else []

    def call_requirements(self, train_id: int, stops: List[str]) -> Optional[List[Call]]:
        """
        Dwell and earliest departure at each stop, from timetable and connections.

        Returns:
            Optional[List[Call]]: One per stop, or None if a connection cannot be met
            because its feeder train has no booked arrival there.
        """
        profile = self.profiles.get(train_id)
        if not profile:
            return [Call(self.dwell, 0) for _ in stops]

        backwards = stops != profile.stops and stops == profile.stops[::-1]
        calls = []
        for i, station in enumerate(stops):
            details = profile.calls.get(len(stops) - 1 - i if backwards else i, {})
            not_before = details.get("depart", 0)
            if i + 1 < len(stops):
                for link in profile.connections:
                    if link["station"] != station:
                        continue
                    arrival = self.arrivals.get((link["from_train"], station))
                    if arrival is None:
                        return None
                    not_before = max(not_before, arrival + link.get("min_transfer", 0))
            calls.append(Call(details.get("dwell", self.dwell), not_before))
        return calls

    def book_journey(
        self,
        train_id: int,
        stops: List[str],
        legs: List[List[List[str]]],
        color: Tuple[int, int, int],
        start_time: int,
        step: int,
        margin: float
    ) -> Tuple[List[ScheduleEvent], int, float]:
        """
        Searches for the whole journey first, then books its track and station space.

        Args:
            legs: One list of candidate paths for each consecutive pair of stops.
        """
        t0 = time.perf_counter()
        calls = self.call_requirements(train_id, stops)
        moves, conflicts = [], 0
        if calls and len(legs) == len(stops) - 1:
            kept = [i for i, paths in enumerate(legs) if len(paths[0]) > 1]
            if kept:
                profile = self.profiles.get(train_id)
                moves, conflicts = search_journey(
                    self.table, self.graph, [legs[i] for i in kept], start_time, step, margin,
                    [calls[0]] + [calls[i + 1] for i in kept],
                    profile.length_m if profile else 0.0,
                    self.default_platforms, self._run_times(train_id)
                )

        events = [
            ScheduleEvent(
                train_id, m.source, m.target, m.depart, m.arrive, color,
                line=m.line, from_track=m.from_track, to_track=m.to_track
            )
            for m in moves
        ]
        if events:
            events[0].first_of_trip = True
            events[-1].last_of_trip = True
            self._book(train_id, events, calls)
        return events, conflicts, (time.perf_counter() - t0) * 1000.0

    def _book(self, train_id: int, events: List[ScheduleEvent], calls: List[Call]) -> None:
        """Records a found journey in the reservation table."""
        first, last = events[0], events[-1]
        self.table.occupy(first.source, first.start_time - calls[0].dwell, first.start_time, first.from_track)
        for i, evt in enumerate(events):
            self.table.reserve(evt.source, evt.target, evt.start_time, evt.end_time, train_id, evt.line)
            if i + 1 < len(events):
                leaves = max(events[i + 1].start_time, evt.end_time + 1)
            else:
                leaves = evt.end_time + max(1, calls[-1].dwell)
            self.table.occupy(evt.target, evt.end_time, leaves, evt.to_track)
            self.arrivals.setdefault((train_id, evt.target), evt.end_time)

    def _run_times(self, train_id: int):
        """Returns this train's cached section run-time function."""
        profile = self.profiles.get(train_id)
        speed = self.max_speed(train_id)
        accel = (profile and profile.acceleration_ms2) or self.acceleration
        brake = (profile and profile.braking_ms2) or self.braking
        cache: Dict[tuple, int] = {}

        def run_time(u: str, v: str, from_rest: bool, to_rest: bool) -> int:
            key = (u, v, from_rest, to_rest)
            if key not in cache:
                seconds = self.graph.run_time(
                    u, v, speed, accel if from_rest else None, brake if to_rest else None
                )
                cache[key] = math.ceil(seconds * (1 + self.allowance) - 1e-9)
            return cache[key]

        return run_time

    @abstractmethod
    def schedule_route(
        self,
        train_id: int,
        stops: List[str],
        color: Tuple[int, int, int],
        start_time: int,
        priority: int = 2
    ) -> Tuple[List[ScheduleEvent], int, float]:
        """
        Schedules a full multi-stop train route.

        Events cover every section of the route and respect every constraint. If no
        such journey exists, no events are returned and nothing is reserved.

        Returns:
            Tuple[List[ScheduleEvent], int, float]: (Events, rejected departure attempts, latency ms)
        """
