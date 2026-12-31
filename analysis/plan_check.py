"""
Turns planned lines into trains, books them in the real scheduler and measures
what passengers and trains actually get.
"""

import csv
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional
from analysis.lines import Line, Timing
from analysis.parallel import search_all
from analysis.service_model import Demand, Score, Service, score
from core.config_manager import ConfigManager
from core.models import RailwayGraph, RouteConfig, ScheduleEvent
from core.simulation_engine import SimulationEngine

DAY = 86400


@dataclass
class Measured:
    """A booked day, rated."""
    passengers: Score
    hold: float  # Average seconds a trip loses to other trains
    errors: int  # Schedule rules broken, which should be zero
    events: List[ScheduleEvent]
    hold_weight: float = 0.25  # How much a second of a train held up counts against a plan

    @property
    def rank(self) -> float:
        """Lower is better."""
        return self.passengers.cost + self.hold_weight * self.hold


@dataclass
class Plan:
    """The recommended lines, their trains and how they perform."""
    lines: List[Line]
    trains: Dict[int, RouteConfig]
    result: Measured
    current: Optional[Measured]  # The map's own trains, for comparison
    idle: int  # Trains left out because more would only get in the way
    rated: int = 0  # Plans the search tried


def to_trains(lines: List[Line], timing: Timing, colors: list, first_id: int = 101) -> Dict[int, RouteConfig]:
    """One manifest per train, spaced evenly along each line's cycle."""
    trains: Dict[int, RouteConfig] = {}
    tid = first_id
    for number, line in enumerate(lines):
        gap = timing.headway(line)
        for i in range(line.trains):
            trains[tid] = RouteConfig(tid, list(line.stops), colors[number % len(colors)],
                                      start_delay=int(i * gap), layover_s=timing.layover)
            tid += 1
    return trains


def _trips(events: List[ScheduleEvent]) -> Dict[int, List[List[ScheduleEvent]]]:
    trips: Dict[int, List[List[ScheduleEvent]]] = {}
    for e in events:
        if e.first_of_trip:
            trips.setdefault(e.train_id, []).append([])
        trips[e.train_id][-1].append(e)
    return trips


def measure(graph: RailwayGraph, trains: Dict[int, RouteConfig], cfg: ConfigManager,
            algorithm: str = "FIRST_FIT") -> Measured:
    """Books a day of these trains and rates the service they give."""
    engine = SimulationEngine(graph, cfg)
    engine.set_algorithm(algorithm)
    events: List[ScheduleEvent] = []
    engine.start(trains, {}, events)
    timing = Timing(graph, cfg)

    departures: Dict[tuple, List[int]] = {}  # (stops, position) -> times
    rides: Dict[tuple, List[int]] = {}
    holds: List[float] = []
    for tid, trips in _trips(events).items():
        for number, trip in enumerate(trips):
            stops = tuple(trains[tid].trip_stops(number))
            left, position = None, 0
            for e in trip:
                if left is None and e.source == stops[position]:
                    left = e.start_time
                    departures.setdefault((stops, position), []).append(left % DAY)
                if left is not None and e.target == stops[position + 1]:
                    onward = e.end_time + timing.dwell  # Includes waiting to leave again
                    rides.setdefault((stops, position), []).append(onward - left)
                    left, position = None, position + 1
                    if position + 1 == len(stops):
                        break
            holds.append(max(0.0, trip[-1].end_time - trip[0].start_time - timing.one_way(stops)))

    services = []
    for stops in {key[0] for key in departures}:
        waits, times, counts = [], [], []
        for i in range(len(stops) - 1):
            seen = sorted(departures.get((stops, i), []))
            if not seen:
                break
            gaps = [b - a for a, b in zip(seen, seen[1:])] + [seen[0] + DAY - seen[-1]]
            waits.append(sum(g * g for g in gaps) / (2 * DAY))  # Average wait for a random arrival
            times.append(sum(rides[(stops, i)]) / len(rides[(stops, i)]))
            counts.append(len(seen))
        services.append(Service(list(stops[:len(times) + 1]), waits, times,
                                min(counts, default=0)))
    settings = cfg.data["planner"]
    rated = score(Demand(graph, settings=settings), services, detail=True, penalty=settings["change_penalty_seconds"],
                  unserved=3600 * settings["unserved_hours"])
    hold = sum(holds) / len(holds) if holds else 0.0
    return Measured(rated, hold, len(engine.violations), events, settings["hold_weight"])


def make_plan(
    graph: RailwayGraph, cfg: ConfigManager, trains: int, seconds: float = 20.0,
    current: Optional[Dict[int, RouteConfig]] = None, algorithm: str = "FIRST_FIT", seed: Optional[int] = None,
    stop: Callable[[], bool] = lambda: False, progress: Callable[[str], None] = lambda stage: None
) -> Optional[Plan]:
    """
    Searches for lines, then keeps whichever of the best few does best when booked.

    Returns None if the network has no two stations joined or the run was stopped.
    """
    progress("Searching for routes…")
    found, rated = search_all(graph, cfg, trains, seconds, seed, stop)
    if not found or stop():
        return None
    progress("Checking the best plans in the scheduler…")
    colors, timing = cfg.get_preset_train_colors(), Timing(graph, cfg)
    best = None
    for lines in found:
        fleet = to_trains(list(lines), timing, colors)
        result = measure(graph, fleet, cfg, algorithm)
        if result.errors == 0 and (best is None or result.rank < best[2].rank):
            best = (list(lines), fleet, result)
        if stop():
            return None
    if best is None:
        return None
    baseline = measure(graph, current, cfg, algorithm) if current else None
    return Plan(best[0], best[1], best[2], baseline, trains - len(best[1]), rated)


def clock(seconds: int) -> str:
    """HH:MM within the day."""
    return f"{seconds % DAY // 3600:02d}:{seconds % 3600 // 60:02d}"


def write_timetable(path, plan: Plan) -> None:
    """Saves every booked movement of the day as a CSV file."""
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["train", "route", "from", "to", "departs", "arrives"])
        for e in sorted(plan.result.events, key=lambda e: (e.train_id, e.start_time)):
            stops = plan.trains[e.train_id].stops
            writer.writerow([e.train_id, f"{stops[0]} - {stops[-1]}", e.source, e.target,
                             clock(e.start_time), clock(e.end_time)])
