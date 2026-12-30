"""
Smart Rail Operator Reports.

Runs a planned timetable through many randomised days and summarises punctuality,
knock-on delay and capacity use.
"""

import random
from typing import Dict, List
from core.config_manager import ConfigManager
from core.execution import Disruption, Outcome, execute
from core.models import RailwayGraph, RouteConfig, ScheduleEvent
from core.simulation_engine import SimulationEngine


def plan_day(graph: RailwayGraph, trains: Dict[int, RouteConfig], algorithm: str, cfg: ConfigManager):
    """Plans one day and returns (engine, movements)."""
    engine = SimulationEngine(graph, cfg)
    engine.set_algorithm(algorithm)
    events: List[ScheduleEvent] = []
    engine.start(trains, {}, events)
    return engine, events


def random_disruption(events: List[ScheduleEvent], rng: random.Random, settings: dict) -> Disruption:
    """
    Draws one day's delays.

    Some trains start late (exponential), runs take up to a fraction longer, and
    stops overrun (exponential).
    """
    result = Disruption()
    for tid in sorted({e.train_id for e in events}):
        if rng.random() < settings["departure_delay_probability"]:
            result.departure[tid] = int(rng.expovariate(1 / max(1, settings["departure_delay_mean_seconds"])))
    for i, e in enumerate(events):
        extra = rng.random() * settings["run_extra_fraction"] * (e.end_time - e.start_time)
        result.running[i] = int(extra)
        if settings["dwell_extra_mean_seconds"] > 0:
            result.dwell[i] = int(rng.expovariate(1 / settings["dwell_extra_mean_seconds"]))
    return result


def arrival_delays(
    trains: Dict[int, RouteConfig], events: List[ScheduleEvent], outcome: Outcome
) -> Dict[int, List[int]]:
    """Lateness at each requested stop, per train, against booked or planned arrival."""
    delays: Dict[int, List[int]] = {}
    seen = set()
    for i, e in enumerate(events):
        cfg = trains[e.train_id]
        if e.target not in cfg.stops:
            continue
        booked = None
        if (e.train_id, e.target) not in seen:
            booked = cfg.calls.get(cfg.stops.index(e.target), {}).get("arrive")
            seen.add((e.train_id, e.target))
        due = e.end_time if booked is None else booked
        delays.setdefault(e.train_id, []).append(max(0, outcome.arrivals[i] - due))
    return delays


def capacity_use(graph: RailwayGraph, events: List[ScheduleEvent], window: int) -> Dict[str, float]:
    """Share of the window each section's lines are occupied, from 0 to 1."""
    busy: Dict[frozenset, float] = {}
    for e in events:
        overlap = max(0, min(e.end_time, window) - e.start_time)
        key = frozenset((e.source, e.target))
        busy[key] = busy.get(key, 0) + overlap
    return {
        f"{u} - {v}": min(1.0, busy.get(frozenset((u, v)), 0) / (window * attrs["tracks"]))
        for u, v, attrs in graph.graph.edges(data=True)
    }


def summarise(delays: List[int], punctual_within: int) -> Dict[str, float]:
    """Mean, 95th percentile, worst and share on time of a set of delays in seconds."""
    if not delays:
        return {"calls": 0, "punctuality": 1.0, "mean_s": 0.0, "p95_s": 0.0, "max_s": 0.0}
    ordered = sorted(delays)
    return {
        "calls": len(ordered),
        "punctuality": sum(d <= punctual_within for d in ordered) / len(ordered),
        "mean_s": sum(ordered) / len(ordered),
        "p95_s": ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))],
        "max_s": ordered[-1],
    }


def run_scenario(
    graph: RailwayGraph,
    trains: Dict[int, RouteConfig],
    algorithm: str,
    cfg: ConfigManager,
    runs: int = 100,
    seed: int = 1,
    closures: List[tuple] = ()
) -> dict:
    """
    Plans once, then simulates many randomised days.

    Returns:
        dict: Overall and per-train delay figures, capacity use and missed connections.
    """
    engine, events = plan_day(graph, trains, algorithm, cfg)
    settings = cfg.data["disruption"]
    rng = random.Random(seed)
    every: List[int] = []
    per_train: Dict[int, List[int]] = {}
    missed = deadlocks = 0
    for _ in range(runs):
        day = random_disruption(events, rng, settings)
        day.closures = list(closures)
        outcome = execute(
            graph, trains, events, day, engine.scheduler.min_headway, engine.scheduler.dwell,
            settings["connection_max_hold_seconds"], engine.scheduler.allowance,
            settings["min_turnaround_seconds"]
        )
        missed += len(outcome.missed_connections)
        deadlocks += outcome.deadlocked
        for tid, values in arrival_delays(trains, events, outcome).items():
            per_train.setdefault(tid, []).extend(values)
            every.extend(values)

    within = settings["punctual_within_seconds"]
    return {
        "algorithm": algorithm,
        "runs": runs,
        "unroutable_trains": sorted(engine.unroutable_trains),
        "schedule_violations": len(engine.violations),
        "overall": summarise(every, within),
        "trains": {tid: summarise(v, within) for tid, v in sorted(per_train.items())},
        "capacity_use": capacity_use(graph, events, cfg.get("simulation", "day_window_seconds", 86400)),
        "missed_connections_per_day": missed / max(1, runs),
        "deadlocked_days": deadlocks,
    }
