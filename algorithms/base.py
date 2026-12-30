"""
Smart Rail Base Scheduling & Reservation Table Primitives.

Defines the spatial-temporal reservation table and abstract BaseScheduler interface
shared across all deconfliction solvers.
"""

import math
import time
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple
from algorithms.dijkstra import dijkstra_path
from algorithms.route_search import search_journey
from core.models import RailwayGraph, RouteConfig, ScheduleEvent


class ReservationTable:
    """Manages track block occupancy on graph edges and platform occupancy at stations."""

    def __init__(self, safety_margin: float = 180.0):
        """Initializes empty reservation table with specified safety headway."""
        self.safety_margin = safety_margin
        self.reservations: Dict[Tuple[str, str], List[Tuple[float, float, int]]] = {}
        self.platforms: Dict[str, List[Tuple[float, float]]] = {}
        self._windows: Dict[Tuple[str, int], List[Tuple[float, float]]] = {}

    def reset(self) -> None:
        """Clears all track and platform reservations."""
        self.reservations.clear()
        self.platforms.clear()
        self._windows.clear()

    def earliest_clear(self, u: str, v: str, start: float, duration: float, margin: float) -> float:
        """Returns start if (u, v) is free for the run, else a later time worth retrying."""
        clear = start
        for r_start, r_end, _ in self.reservations.get(self.get_edge_key(u, v), ()):
            if start < r_end + margin and start + duration > r_start - margin:
                clear = max(clear, r_end + margin)
        return clear

    def occupy(self, station: str, start: float, end: float) -> None:
        """Takes one platform at a station during [start, end)."""
        self.platforms.setdefault(station, []).append((start, end))
        self._windows = {k: v for k, v in self._windows.items() if k[0] != station}

    def free_windows(self, station: str, capacity: int) -> List[Tuple[float, float]]:
        """Returns the time windows in which a station has at least one free platform."""
        cached = self._windows.get((station, capacity))
        if cached is not None:
            return cached

        changes = []
        for start, end in self.platforms.get(station, ()):
            changes += [(start, 1), (end, -1)]
        windows: List[Tuple[float, float]] = []
        used = 0
        free_from = -math.inf
        for moment, step in sorted(changes):
            was_full = used >= capacity
            used += step
            if not was_full and used >= capacity:
                if moment > free_from:
                    windows.append((free_from, moment))
            elif was_full and used < capacity:
                free_from = moment
        windows.append((free_from, math.inf))
        self._windows[(station, capacity)] = windows
        return windows

    def get_edge_key(self, u: str, v: str) -> Tuple[str, str]:
        """Returns a canonical alphabetical key for an undirected track segment."""
        return (u, v) if u < v else (v, u)

    def check_conflict(
        self,
        u: str,
        v: str,
        start: float,
        end: float,
        margin: Optional[float] = None
    ) -> bool:
        """
        Checks whether the track segment (u, v) is occupied during [start, end].

        Returns:
            bool: True if conflicting reservation exists, False if free.
        """
        effective_margin = self.safety_margin if margin is None else margin
        edge_key = self.get_edge_key(u, v)

        if edge_key not in self.reservations:
            return False

        for r_start, r_end, _ in self.reservations[edge_key]:
            if start < (r_end + effective_margin) and end > (r_start - effective_margin):
                return True
        return False

    def reserve(self, u: str, v: str, start: float, end: float, train_id: int) -> None:
        """Locks a temporal interval [start, end] on track (u, v) for a train."""
        edge_key = self.get_edge_key(u, v)
        if edge_key not in self.reservations:
            self.reservations[edge_key] = []
        self.reservations[edge_key].append((start, end, train_id))

    def cleanup_old(self, current_time: int) -> None:
        """Purges reservations that expired before current simulation tick."""
        keys_to_remove = []
        for key, res_list in self.reservations.items():
            active = [r for r in res_list if r[1] > current_time - 100]
            if active:
                self.reservations[key] = active
            else:
                keys_to_remove.append(key)

        for k in keys_to_remove:
            del self.reservations[k]

        for station, stays in self.platforms.items():
            self.platforms[station] = [s for s in stays if s[1] > current_time - 100]
        self._windows.clear()


class BaseScheduler(ABC):
    """Abstract base class for all multi-train scheduling and deconfliction algorithms."""

    default_platforms = 2  # Overridden from config by the engine
    dwell = 120  # Seconds

    def __init__(self, graph: RailwayGraph, safety_margin: float = 180.0):
        """Initializes scheduler with reference graph model and reservation table."""
        self.graph = graph
        self.table = ReservationTable(safety_margin)
        self.train_speeds: Dict[int, float] = {}  # Trains slower than some track limits

    def reset(self) -> None:
        """Clears all active reservations."""
        self.table.reset()

    def cleanup_old_reservations(self, current_time: int) -> None:
        """Purges expired reservations from table."""
        self.table.cleanup_old(current_time)

    @property
    def min_headway(self) -> float:
        """Smallest gap this solver intends to leave between trains on one segment."""
        return self.table.safety_margin

    def planning_order(self, configs: List[RouteConfig]) -> List[RouteConfig]:
        """Returns the order in which trains book track. Defaults to first-come-first-served."""
        return list(configs)

    def resolve_paths(self, stops: List[str]) -> List[List[str]]:
        """
        Finds the shortest path for every leg before any track is reserved.

        Returns:
            List[List[str]]: One path per leg, or an empty list if any leg is unreachable.
        """
        paths = [dijkstra_path(self.graph, a, b) for a, b in zip(stops, stops[1:])]
        return paths if all(paths) else []

    def capacity(self, station: str) -> int:
        """Number of trains a station can hold at once."""
        return max(1, self.graph.platforms.get(station, self.default_platforms))

    def book_journey(
        self,
        train_id: int,
        legs: List[List[List[str]]],
        color: Tuple[int, int, int],
        start_time: int,
        step: int,
        margin: float
    ) -> Tuple[List[ScheduleEvent], int, float]:
        """Searches for the whole journey first, then books its track and platforms."""
        t0 = time.perf_counter()
        legs = [paths for paths in legs if len(paths[0]) > 1]
        moves, conflicts = [], 0
        if legs:
            moves, conflicts = search_journey(
                self.table, legs, start_time, step, margin, self.dwell, self.capacity,
                lambda u, v: self.graph.run_time(u, v, self.train_speeds.get(train_id))
            )

        events = [ScheduleEvent(train_id, u, v, start, end, color) for u, v, start, end in moves]
        if events:
            events[0].first_of_trip = True
            events[-1].last_of_trip = True

        for i, evt in enumerate(events):
            self.table.reserve(evt.source, evt.target, evt.start_time, evt.end_time, train_id)
            if i == 0:
                self.table.occupy(evt.source, evt.start_time - self.dwell, evt.start_time)
            if i + 1 < len(events):
                leaves = max(events[i + 1].start_time, evt.end_time + 1)
            else:
                leaves = evt.end_time + self.dwell
            self.table.occupy(evt.target, evt.end_time, leaves)

        return events, conflicts, (time.perf_counter() - t0) * 1000.0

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

        Events must cover every track segment of the route and respect platform limits.
        If any stop is unreachable, no events are returned and nothing is reserved.

        Returns:
            Tuple[List[ScheduleEvent], int, float]: (Events, Conflicts avoided count, Latency in ms)
        """
        pass
