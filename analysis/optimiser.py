"""
Smart Rail Booking-Order Optimiser.

Trains are booked one at a time, so the order decides who waits. This searches over
orders to reduce priority-weighted journey time. It starts from the orders the
standard solvers use, which are the baselines it has to beat, then tries moving one
train at a time. It is a heuristic: it does not prove an order is optimal.
"""

import random
from dataclasses import dataclass
from typing import Dict, List
from core.config_manager import ConfigManager
from core.models import RailwayGraph, RouteConfig, ScheduleEvent
from core.simulation_engine import SimulationEngine

WEIGHTS = {1: 3.0, 2: 2.0, 3: 1.0}  # Cost of one second for each priority
UNPLANNED_COST = 1e12


@dataclass
class OptimisationResult:
    """Best order found and how it compares with the baselines."""
    order: List[int]
    cost: float
    events: List[ScheduleEvent]
    baselines: Dict[str, float]
    plans_tried: int


def plan_in_order(graph, trains, order, cfg, algorithm="FIRST_FIT"):
    """Plans the day booking trains in the given order; returns (cost, events)."""
    engine = SimulationEngine(graph, cfg)
    engine.set_algorithm(algorithm)
    rank = {tid: i for i, tid in enumerate(order)}
    engine.scheduler.preference = lambda configs: sorted(configs, key=lambda c: rank[c.train_id])
    events: List[ScheduleEvent] = []
    engine.start(trains, {}, events)
    return journey_cost(trains, events), events


def journey_cost(trains: Dict[int, RouteConfig], events: List[ScheduleEvent]) -> float:
    """Priority-weighted seconds from each train's wanted start to the end of its first trip."""
    finish: Dict[int, int] = {}
    for e in events:
        if e.last_of_trip and e.train_id not in finish:
            finish[e.train_id] = e.end_time
    return sum(
        WEIGHTS.get(cfg.priority, 1.0) * (finish[tid] - cfg.start_delay)
        if tid in finish else UNPLANNED_COST
        for tid, cfg in trains.items()
    )


def optimise_order(
    graph: RailwayGraph,
    trains: Dict[int, RouteConfig],
    cfg: ConfigManager,
    iterations: int = 200,
    seed: int = 1,
    algorithm: str = "FIRST_FIT"
) -> OptimisationResult:
    """
    Searches for a booking order with lower cost.

    Args:
        graph: Network.
        trains: Manifests.
        cfg: Simulation settings.
        iterations: Number of single-train moves to try after the baselines.
        seed: Makes the search repeatable.
        algorithm: Solver used to book each train.
    """
    listed = list(trains)
    candidates = {
        "listed order": listed,
        "priority first": sorted(listed, key=lambda t: (trains[t].priority, trains[t].start_delay)),
        "earliest first": sorted(listed, key=lambda t: trains[t].start_delay),
    }
    plans = {name: plan_in_order(graph, trains, order, cfg, algorithm) for name, order in candidates.items()}
    start = min(plans, key=lambda name: plans[name][0])
    best_order, (best_cost, best_events) = list(candidates[start]), plans[start]

    rng = random.Random(seed)
    tried = len(plans)
    for _ in range(iterations if len(listed) > 1 else 0):
        order = list(best_order)
        moved = order.pop(rng.randrange(len(order)))
        order.insert(rng.randrange(len(order) + 1), moved)
        if order == best_order:
            continue
        cost, events = plan_in_order(graph, trains, order, cfg, algorithm)
        tried += 1
        if cost < best_cost:
            best_order, best_cost, best_events = order, cost, events

    return OptimisationResult(
        best_order, best_cost, best_events, {n: p[0] for n, p in plans.items()}, tried
    )
