"""
Smart Rail Event-Driven Execution of a Planned Day.

Replays a plan with disruption applied. Trains keep the planned order on every line
and station track, so a late train holds back the ones behind it (knock-on delay).
Each departure and arrival is an event; an event moving later wakes only the events
that depend on it.
"""

import heapq
import math
from dataclasses import dataclass, field
from typing import Dict, List, Tuple
from core.models import RailwayGraph, RouteConfig, ScheduleEvent

Point = Tuple[int, str]  # (movement index, "D" departure or "A" arrival)


@dataclass
class Disruption:
    """What goes wrong on one day. All times are seconds."""
    departure: Dict[int, int] = field(default_factory=dict)  # Train id -> late start
    running: Dict[int, int] = field(default_factory=dict)  # Movement index -> extra run time
    dwell: Dict[int, int] = field(default_factory=dict)  # Movement index -> extra stop after it
    closures: List[tuple] = field(default_factory=list)  # Unplanned, as RailwayGraph.closures


@dataclass
class Outcome:
    """What actually happened."""
    departures: List[int]
    arrivals: List[int]
    missed_connections: List[Tuple[int, str, int]]  # (train, station, feeder train)
    deadlocked: bool = False


def execute(
    graph: RailwayGraph,
    trains: Dict[int, RouteConfig],
    events: List[ScheduleEvent],
    disruption: Disruption,
    headway: float,
    default_dwell: int,
    max_connection_hold: int = 600,
    allowance: float = 0.0,
    min_turnaround: int = 1800
) -> Outcome:
    """
    Works out actual times for every planned movement.

    With no disruption the outcome equals the plan exactly.

    Args:
        graph: Network of the plan.
        trains: Manifests of the plan.
        events: The planned movements.
        disruption: Delays and closures to apply.
        headway: Spacing to keep between trains.
        default_dwell: Wait at stops that do not set their own.
        max_connection_hold: Longest a train waits past its booked time for a late feeder.
        allowance: Recovery margin built into planned run times, as a fraction. A late
            train can use it to catch up.
        min_turnaround: Shortest turnaround at the end of a trip.

    Returns:
        Outcome: Actual departure and arrival per movement, in the order of `events`.
    """
    builder = _Constraints(
        graph, trains, events, disruption, headway, default_dwell, allowance, min_turnaround
    )
    builder.own_train()
    builder.lines()
    builder.stations()
    builder.connections(max_connection_hold)
    times, deadlocked = builder.solve()
    missed = builder.missed(times)
    return Outcome(
        [times[(i, "D")] for i in range(len(events))],
        [times[(i, "A")] for i in range(len(events))],
        missed, deadlocked
    )


class _Constraints:
    """Builds and solves the "not before" relations between departures and arrivals."""

    def __init__(self, graph, trains, events, disruption, headway, dwell, allowance, turnaround):
        """Starts every point at its planned time."""
        self.graph, self.trains, self.events = graph, trains, events
        self.disruption, self.headway, self.dwell = disruption, headway, dwell
        self.turnaround = turnaround
        self.planned = {(i, k): (e.start_time if k == "D" else e.end_time)
                        for i, e in enumerate(events) for k in "DA"}
        self.times = dict(self.planned)
        self.after: Dict[Point, List[Tuple[Point, float, float]]] = {}
        self.waits: List[tuple] = []  # (train, station, feeder, arrival point, departure point, transfer)
        self.run = [(e.end_time - e.start_time) / (1 + allowance) + disruption.running.get(i, 0)
                    for i, e in enumerate(events)]
        self.journeys: Dict[int, List[int]] = {}
        for i in sorted(range(len(events)), key=lambda j: (events[j].start_time, events[j].end_time)):
            self.journeys.setdefault(events[i].train_id, []).append(i)
        self.following = {a: b for js in self.journeys.values() for a, b in zip(js, js[1:])
                          if not events[a].last_of_trip}

    def link(self, before: Point, after: Point, lag: float) -> None:
        """Requires time[after] >= time[before] + lag, but never more than the plan allowed."""
        lag = min(lag, self.planned[after] - self.planned[before])
        self.after.setdefault(before, []).append((after, lag, float("inf")))

    def stop_time(self, i: int) -> int:
        """Planned minimum wait after movement i before the same train leaves."""
        nxt = self.following.get(i)
        if nxt is None:
            return 0
        evt, cfg = self.events[i], self.trains[self.events[i].train_id]
        gap = self.events[nxt].start_time - evt.end_time
        if evt.target not in cfg.stops:
            return 0
        details = cfg.calls.get(cfg.stops.index(evt.target), {})
        return min(gap, details.get("dwell", self.dwell)) + self.disruption.dwell.get(i, 0)

    def own_train(self) -> None:
        """A train arrives after running and leaves after stopping."""
        for tid, journey in self.journeys.items():
            first = journey[0]
            late = self.disruption.departure.get(tid, 0)
            self.times[(first, "D")] += late
            for i in journey:
                self.after.setdefault((i, "D"), []).append(((i, "A"), self.run[i], float("inf")))
            for a, b in zip(journey, journey[1:]):
                layover = self.events[b].start_time - self.events[a].end_time
                lag = self.stop_time(a) if a in self.following else min(layover, self.turnaround)
                self.after.setdefault((a, "A"), []).append(((b, "D"), lag, float("inf")))

    def lines(self) -> None:
        """Keeps the planned order and spacing on every running line."""
        lines: Dict[tuple, List[int]] = {}
        for i, e in enumerate(self.events):
            lines.setdefault((frozenset((e.source, e.target)), e.line), []).append(i)
        for bookings in lines.values():
            bookings.sort(key=lambda j: self.events[j].start_time)
            for p, q in zip(bookings, bookings[1:]):
                a, b = self.events[p], self.events[q]
                if a.train_id == b.train_id:
                    continue
                blocks = self.graph.graph.edges[a.source, a.target]["blocks"]
                if a.source == b.source and blocks > 1:
                    self.link((p, "D"), (q, "D"), self.run[p] / blocks + self.headway)
                    self.link((p, "A"), (q, "D"), self.run[q] / blocks + self.headway - self.run[q])
                else:
                    self.link((p, "A"), (q, "D"), self.headway)

    def stations(self) -> None:
        """A train may not set off towards a station track until the one before has left it."""
        visits: Dict[tuple, list] = {}  # (station, track) -> (planned arrival, train, leave, wait, entry)
        for tid, journey in self.journeys.items():
            for i in journey:
                e = self.events[i]
                if e.first_of_trip:
                    boarding = self.dwell
                    visits.setdefault((e.source, e.from_track), []).append(
                        (e.start_time - boarding, tid, ((i, "D"), 0), (i, boarding))
                    )
                nxt = self.following.get(i)
                leave = ((nxt, "D"), 0) if nxt is not None else ((i, "A"), self.dwell)
                visits.setdefault((e.target, e.to_track), []).append(
                    (e.end_time, tid, leave, (i, None))
                )
        for queue in visits.values():
            queue.sort(key=lambda v: v[0])
            for (_, tid, (point, wait), _), (_, other, _, (i, boarding)) in zip(queue, queue[1:]):
                if tid == other:
                    continue
                # Holding the departure is what delays the arrival
                lag = wait + boarding if boarding is not None else wait - self.run[i]
                self.link(point, (i, "D"), lag)

    def connections(self, max_hold: int) -> None:
        """Holds connecting trains for late feeders, up to a limit."""
        for tid, cfg in self.trains.items():
            for connection in cfg.connections:
                station, feeder = connection["station"], connection["from_train"]
                arrival = next((i for i in self.journeys.get(feeder, [])
                                if self.events[i].target == station), None)
                departure = next((i for i in self.journeys.get(tid, [])
                                  if self.events[i].source == station), None)
                if arrival is None or departure is None:
                    continue
                transfer = connection.get("min_transfer", 0)
                latest = self.planned[(departure, "D")] + max_hold
                self.after.setdefault((arrival, "A"), []).append(((departure, "D"), transfer, latest))
                self.waits.append((tid, station, feeder, (arrival, "A"), (departure, "D"), transfer))

    def missed(self, times: Dict[Point, int]) -> List[Tuple[int, str, int]]:
        """Connections that left before the feeder's passengers could board."""
        return [
            (tid, station, feeder)
            for tid, station, feeder, arrival, departure, transfer in self.waits
            if times[departure] < times[arrival] + transfer
        ]

    def closed_until(self, point: Point, time: float) -> float:
        """Pushes a departure past any unplanned closure it would run into."""
        i, kind = point
        if kind != "D":
            return time
        e = self.events[i]
        moved = True
        while moved:
            moved = False
            for what, key, start, end in self.disruption.closures:
                if what == "track":
                    hit = key == frozenset((e.source, e.target)) and time < end and time + self.run[i] > start
                else:
                    hit = key == e.target and time + self.run[i] >= start and time + self.run[i] < end
                if hit:
                    time, moved = end if what == "track" else end - self.run[i], True
        return time

    def solve(self) -> Tuple[Dict[Point, int], bool]:
        """Propagates lateness earliest-first until every relation holds."""
        times = self.times
        for point in times:
            times[point] = self.closed_until(point, times[point])
        queue = [(t, p) for p, t in times.items()]
        heapq.heapify(queue)
        budget = 50 * len(queue) + 1000  # Only a circular wait can exhaust this
        while queue and budget:
            budget -= 1
            time, point = heapq.heappop(queue)
            if time < times[point]:
                continue
            for later, lag, latest in self.after.get(point, ()):
                wanted = self.closed_until(later, min(latest, times[point] + lag))
                if wanted > times[later]:
                    times[later] = wanted
                    heapq.heappush(queue, (wanted, later))
        return {p: math.ceil(t - 1e-6) for p, t in times.items()}, bool(queue)
