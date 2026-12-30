"""
Smart Rail Independent Schedule Validator.

Re-checks a finished schedule against the track layout and train manifests. It shares
no logic with the schedulers or their reservation table, so it can catch their mistakes.
"""

from dataclasses import dataclass, field
from typing import Dict, List
from core.models import RailwayGraph, RouteConfig, ScheduleEvent


@dataclass
class ValidationReport:
    """Outcome of validating one schedule."""
    violations: List[str] = field(default_factory=list)
    events_checked: int = 0
    restart_jumps: int = 0  # Trains moved back to their first stop between trips (not modelled)
    peak_station_occupancy: int = 0  # Most trains standing at one station at once

    @property
    def ok(self) -> bool:
        """True when no rule was broken."""
        return not self.violations


def validate_schedule(
    graph: RailwayGraph,
    trains: Dict[int, RouteConfig],
    events: List[ScheduleEvent],
    min_headway: float,
    dwell: int,
    default_platforms: int = 2
) -> ValidationReport:
    """
    Checks every train's journey and every track segment's spacing.

    Args:
        graph: Track layout the schedule was planned on.
        trains: Manifests the schedule must satisfy.
        events: All booked track movements, in any order.
        min_headway: Smallest allowed gap between two trains on one track segment.
        dwell: Smallest allowed wait at a requested stop.
        default_platforms: Capacity of stations that do not set their own.

    Returns:
        ValidationReport: Broken rules plus summary figures.
    """
    report = ValidationReport(events_checked=len(events))
    by_train: Dict[int, List[ScheduleEvent]] = {}
    for evt in events:
        by_train.setdefault(evt.train_id, []).append(evt)

    for tid in sorted(set(by_train) - set(trains)):
        report.violations.append(f"Train #{tid} is scheduled but has no manifest")

    stays: Dict[str, List[tuple]] = {}
    for tid, cfg in trains.items():
        journey = sorted(by_train.get(tid, []), key=lambda e: (e.start_time, e.end_time))
        _check_journey(graph, cfg, journey, dwell, report, stays)

    _check_headway(events, min_headway, report)
    for station, intervals in sorted(stays.items()):
        peak = _peak(intervals)
        limit = max(1, graph.platforms.get(station, default_platforms))
        if peak > limit:
            report.violations.append(f"{station} holds {peak} trains but has {limit} platforms")
        report.peak_station_occupancy = max(report.peak_station_occupancy, peak)
    return report


def _check_journey(graph, cfg, journey, dwell, report, stays) -> None:
    """Checks one train: real tracks, unbroken movement, timing and stop order."""
    tid = cfg.train_id
    add = report.violations.append
    # Repeated consecutive stops need no movement
    stops = [s for i, s in enumerate(cfg.stops) if i == 0 or s != cfg.stops[i - 1]]
    if len(stops) < 2:
        return
    if not journey:
        add(f"Train #{tid} has no schedule")
        return

    if journey[0].start_time < cfg.start_delay:
        add(f"Train #{tid} departs at {journey[0].start_time}, before its delay {cfg.start_delay}")

    target_idx = 1  # Next requested stop to reach
    prev = None
    for evt in journey:
        label = f"Train #{tid} {evt.source} -> {evt.target} at {evt.start_time}"
        if not graph.graph.has_edge(evt.source, evt.target):
            add(f"{label}: no such track")
        else:
            edge = graph.graph.edges[evt.source, evt.target]
            speed = min(edge["speed_kmh"], cfg.max_speed_kmh or edge["speed_kmh"])
            if evt.end_time - evt.start_time < edge["length_km"] * 3600 / speed - 1e-6:
                add(f"{label}: faster than the track or train allows")

        new_trip = prev is None or target_idx == len(stops)
        if new_trip:
            # A train holds a platform while boarding at its origin and after arriving
            if prev is not None:
                stays.setdefault(prev.target, []).append((prev.end_time, prev.end_time + dwell))
            stays.setdefault(evt.source, []).append((evt.start_time - dwell, evt.start_time))
            target_idx = 1
            if evt.source != stops[0]:
                add(f"{label}: trip does not start at {stops[0]}")
            if prev is not None:
                if evt.start_time < prev.end_time:
                    add(f"{label}: overlaps the train's previous trip")
                report.restart_jumps += prev.target != evt.source
        else:
            if prev.target != evt.source:
                add(f"{label}: jumped from {prev.target}")
            reached_stop = prev.target == stops[target_idx - 1] and target_idx > 1
            required = prev.end_time + (dwell if reached_stop else 0)
            if evt.start_time < required:
                add(f"{label}: departs before {required}")
            if prev.target == evt.source:
                leaves = max(evt.start_time, prev.end_time + 1)  # Passing still needs a platform
                stays.setdefault(evt.source, []).append((prev.end_time, leaves))

        if evt.target == stops[target_idx]:
            target_idx += 1
        prev = evt

    stays.setdefault(prev.target, []).append((prev.end_time, prev.end_time + dwell))

    if target_idx != len(stops):
        add(f"Train #{tid} never reaches {stops[target_idx]}")


def _check_headway(events, min_headway, report) -> None:
    """Checks that different trains keep their distance on each undirected segment."""
    segments: Dict[frozenset, List[ScheduleEvent]] = {}
    for evt in events:
        segments.setdefault(frozenset((evt.source, evt.target)), []).append(evt)

    for bookings in segments.values():
        bookings.sort(key=lambda e: e.start_time)
        active: List[ScheduleEvent] = []
        for evt in bookings:
            active = [a for a in active if a.end_time + min_headway > evt.start_time]
            for other in active:
                if other.train_id != evt.train_id:
                    report.violations.append(
                        f"Trains #{other.train_id} and #{evt.train_id} too close on "
                        f"{evt.source} - {evt.target} at {evt.start_time}"
                    )
            active.append(evt)


def _peak(intervals) -> int:
    """Largest number of trains standing at one station at once."""
    changes = sorted([(a, 1) for a, b in intervals if b > a] + [(b, -1) for a, b in intervals if b > a])
    count = best = 0
    for _, step in changes:
        count += step
        best = max(best, count)
    return best
