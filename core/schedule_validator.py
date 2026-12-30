"""
Smart Rail Independent Schedule Validator.

Re-checks a finished schedule against the network and train manifests. It shares no
logic with the schedulers or their reservation table, so it can catch their mistakes.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Tuple
from core.models import RailwayGraph, RouteConfig, ScheduleEvent

Stay = Tuple[int, int, int, bool, bool]  # (from, to, train, is a call, is a wait)


@dataclass
class ValidationReport:
    """Outcome of validating one schedule."""
    violations: List[str] = field(default_factory=list)
    events_checked: int = 0
    peak_station_occupancy: int = 0  # Most trains at one station at once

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
    default_platforms: int = 2,
    acceleration: float = 0.5,
    braking: float = 0.5
) -> ValidationReport:
    """
    Checks every train's journey, every running line, station track and closure.

    Args:
        graph: Network the schedule was planned on.
        trains: Manifests the schedule must satisfy.
        events: All booked movements, in any order.
        min_headway: Smallest allowed gap between two trains on one line.
        dwell: Wait required at a stop that does not set its own.
        default_platforms: Platforms at stations that do not set their own.
        acceleration: m/s² for trains that do not set their own.
        braking: m/s² for trains that do not set their own.

    Returns:
        ValidationReport: Broken rules plus summary figures.
    """
    report = ValidationReport(events_checked=len(events))
    by_train: Dict[int, List[ScheduleEvent]] = {}
    for evt in events:
        by_train.setdefault(evt.train_id, []).append(evt)
    for journey in by_train.values():
        journey.sort(key=lambda e: (e.start_time, e.end_time))

    for tid in sorted(set(by_train) - set(trains)):
        report.violations.append(f"Train #{tid} is scheduled but has no manifest")

    stays: Dict[Tuple[str, int], List[Stay]] = {}
    for tid, cfg in trains.items():
        _Journey(graph, cfg, by_train, dwell, (acceleration, braking), report, stays).check()

    _check_lines(graph, events, min_headway, report)
    _check_station_tracks(graph, trains, stays, default_platforms, report)
    _check_closures(graph, events, stays, report)
    return report


class _Journey:
    """Walks one train's movements in order and collects its station stays."""

    def __init__(self, graph, cfg, by_train, dwell, rates, report, stays):
        """Holds what is needed to check one train."""
        self.graph, self.cfg, self.by_train = graph, cfg, by_train
        self.dwell, self.rates, self.report, self.stays = dwell, rates, report, stays

    def fail(self, message: str) -> None:
        """Records a violation for this train."""
        self.report.violations.append(f"Train #{self.cfg.train_id} {message}")

    def stops_for(self, trip: int) -> List[str]:
        """Requested stops of a trip, without repeated neighbours."""
        stops = self.cfg.trip_stops(trip)
        return [s for i, s in enumerate(stops) if i == 0 or s != stops[i - 1]]

    def call(self, trip: int, index: int) -> dict:
        """Timetable details of one stop."""
        stops = self.cfg.trip_stops(trip)
        if stops != self.cfg.stops:
            index = len(stops) - 1 - index
        return self.cfg.calls.get(index, {})

    def stay(self, station, track, start, end, calling, waiting) -> None:
        """Notes that the train occupies a station track."""
        self.stays.setdefault((station, track), []).append(
            (start, end, self.cfg.train_id, calling, waiting)
        )

    def check(self) -> None:
        """Checks continuity, timing, stop order and timetable."""
        journey = self.by_train.get(self.cfg.train_id, [])
        if len(self.stops_for(0)) < 2:
            return
        if not journey:
            self.fail("has no schedule")
            return
        if journey[0].start_time < self.cfg.start_delay:
            self.fail(f"departs at {journey[0].start_time}, before its delay {self.cfg.start_delay}")

        trip, stops, target = 0, self.stops_for(0), 1
        previous, from_rest, reached = None, True, None
        for evt in journey:
            label = f"{evt.source} -> {evt.target} at {evt.start_time}:"
            new_trip = previous is None or target == len(stops)
            if new_trip:
                if previous is not None:
                    if self.cfg.runs_once:
                        self.fail(f"{label} runs again although it runs only once")
                    trip, target = trip + 1, 1
                    stops = self.stops_for(trip)
                    self.finish(previous, trip - 1)
                    if evt.start_time < previous.end_time:
                        self.fail(f"{label} overlaps its previous trip")
                    if previous.target != evt.source:
                        self.fail(f"{label} jumped from {previous.target}")
                if evt.source != stops[0]:
                    self.fail(f"{label} trip does not start at {stops[0]}")
                details = self.call(trip, 0) if trip == 0 else {}
                if evt.start_time < details.get("depart", 0):
                    self.fail(f"{label} leaves before its booked departure")
                boarding = details.get("dwell", self.dwell)
                self.stay(evt.source, evt.from_track, evt.start_time - boarding, evt.start_time, True, True)
                self.connections(evt, trip)
            else:
                self.between(previous, evt, reached, trip, label)

            if previous is not None:
                stopped = new_trip or evt.start_time > previous.end_time or reached is not None
                self.run_time(previous, from_rest, stopped)
                from_rest = stopped

            if not self.graph.graph.has_edge(evt.source, evt.target):
                self.fail(f"{label} no such track")
            elif evt.line not in self.graph.lines_for(evt.source, evt.target):
                self.fail(f"{label} uses a line closed to that direction")
            reached = None
            if evt.target == stops[target]:
                reached = target
                target += 1
                if evt.target in self.graph.junctions:
                    self.fail(f"{label} calls at a junction")
            previous = evt

        self.run_time(previous, from_rest, True)
        self.finish(previous, trip)
        if target != len(stops):
            self.fail(f"never reaches {stops[target]}")

    def between(self, previous, evt, reached, trip, label) -> None:
        """Checks the change from one movement to the next within a trip."""
        if previous.target != evt.source:
            self.fail(f"{label} jumped from {previous.target}")
            return
        required = previous.end_time
        if reached is not None:
            details = self.call(trip, reached)
            required += details.get("dwell", self.dwell)
            required = max(required, details.get("depart", 0))
            self.connections(evt, trip)
        if evt.start_time < required:
            self.fail(f"{label} departs before {required}")
        if evt.source in self.graph.junctions and evt.start_time != previous.end_time:
            self.fail(f"{label} waits at a junction")
        waiting = evt.start_time > previous.end_time or reached is not None
        leaves = max(evt.start_time, previous.end_time + 1)
        self.stay(evt.source, previous.to_track, previous.end_time, leaves, reached is not None, waiting)

    def connections(self, evt, trip) -> None:
        """Checks that a departure waits for the trains it must connect with."""
        if trip:
            return
        for link in self.cfg.connections:
            if link["station"] != evt.source:
                continue
            feeder = [e for e in self.by_train.get(link["from_train"], []) if e.target == evt.source]
            if not feeder:
                self.fail(f"connects with train #{link['from_train']}, which never arrives at {evt.source}")
            elif evt.start_time < feeder[0].end_time + link.get("min_transfer", 0):
                self.fail(f"leaves {evt.source} without its connection from #{link['from_train']}")

    def finish(self, last, trip) -> None:
        """Adds the stay at the end of a trip."""
        final = self.call(trip, len(self.cfg.stops) - 1).get("dwell", self.dwell)
        self.stay(last.target, last.to_track, last.end_time, last.end_time + max(1, final), True, True)

    def run_time(self, evt, from_rest, to_rest) -> None:
        """Checks a movement is no faster than the track, train, gradient and braking allow."""
        if not self.graph.graph.has_edge(evt.source, evt.target):
            return
        edge = self.graph.graph.edges[evt.source, evt.target]
        metres = edge["length_km"] * 1000
        speed = min(edge["speed_kmh"], self.cfg.max_speed_kmh or edge["speed_kmh"]) / 3.6
        uphill = edge["gradient_permille"] * (1 if edge["uphill_from"] == evt.source else -1)
        pull = 9.81 * uphill / 1000
        accel = max(0.05, (self.cfg.acceleration_ms2 or self.rates[0]) - pull)
        brake = max(0.05, (self.cfg.braking_ms2 or self.rates[1]) + pull)
        inverse = (1 / accel if from_rest else 0) + (1 / brake if to_rest else 0)
        if speed * speed * inverse / 2 <= metres:
            needed = metres / speed + speed * inverse / 2
        else:
            needed = (2 * metres * inverse) ** 0.5
        if evt.end_time - evt.start_time < needed - 1e-6:
            self.fail(f"{evt.source} -> {evt.target} at {evt.start_time}: faster than possible")


def _check_lines(graph, events, headway, report) -> None:
    """Checks spacing between different trains on each running line."""
    lines: Dict[tuple, List[ScheduleEvent]] = {}
    for evt in events:
        lines.setdefault((frozenset((evt.source, evt.target)), evt.line), []).append(evt)

    for bookings in lines.values():
        bookings.sort(key=lambda e: e.start_time)
        first = bookings[0]
        edge = graph.graph.edges[first.source, first.target] if graph.graph.has_edge(first.source, first.target) else {}
        blocks = edge.get("blocks", 1)
        active: List[ScheduleEvent] = []
        for evt in bookings:
            active = [a for a in active if a.end_time + headway > evt.start_time]
            for other in active:
                if other.train_id == evt.train_id:
                    continue
                if other.source == evt.source and blocks > 1:
                    gap_start = (other.end_time - other.start_time) / blocks + headway
                    gap_end = (evt.end_time - evt.start_time) / blocks + headway
                    fine = (evt.start_time >= other.start_time + gap_start - 1e-6
                            and evt.end_time >= other.end_time + gap_end - 1e-6)
                else:
                    fine = False
                if not fine:
                    report.violations.append(
                        f"Trains #{other.train_id} and #{evt.train_id} too close on "
                        f"{evt.source} - {evt.target} at {evt.start_time}"
                    )
            active.append(evt)


def _check_station_tracks(graph, trains, stays, default_platforms, report) -> None:
    """Checks each station track holds one suitable train at a time."""
    at_station: Dict[str, list] = {}
    for (station, index), visits in sorted(stays.items()):
        tracks = graph.station_tracks(station, default_platforms)
        if not 0 <= index < len(tracks):
            report.violations.append(f"{station} has no track {index}")
            continue
        kind, length = tracks[index]
        visits.sort()
        busy_until, occupant = None, None
        for start, end, tid, calling, waiting in visits:
            cfg = trains[tid]
            if calling and kind == "siding" and station not in graph.junctions:
                report.violations.append(f"Train #{tid} calls at a siding in {station}")
            if waiting and cfg.length_m > length:
                report.violations.append(f"Train #{tid} is too long for track {index} at {station}")
            if busy_until is not None and start < busy_until and tid != occupant:
                report.violations.append(
                    f"Trains #{occupant} and #{tid} share track {index} at {station} at {start}"
                )
            if busy_until is None or end > busy_until:
                busy_until, occupant = end, tid
            at_station.setdefault(station, []).extend([(start, 1), (end, -1)])

    for changes in at_station.values():
        count = 0
        for _, step in sorted(changes):
            count += step
            report.peak_station_occupancy = max(report.peak_station_occupancy, count)


def _check_closures(graph, events, stays, report) -> None:
    """Checks nothing uses a section or station while it is closed."""
    for kind, key, start, end in graph.closures:
        if kind == "track":
            used = [(e.start_time, e.end_time, e.train_id) for e in events
                    if frozenset((e.source, e.target)) == key]
        else:
            used = [(v[0], v[1], v[2]) for (s, _), visits in stays.items() if s == key for v in visits]
        for low, high, tid in used:
            if low < end and high > start:
                report.violations.append(f"Train #{tid} uses a closed {kind} at {low}")
