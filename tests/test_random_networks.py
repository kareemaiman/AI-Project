"""
Randomised checks: on many random networks, every solver's schedule must satisfy the
independent validator, and replaying it without disruption must reproduce it exactly.
"""

import random

import pytest

from algorithms import ALGORITHM_REGISTRY
from core.config_manager import ConfigManager
from core.execution import Disruption, execute
from core.models import RailwayGraph, RouteConfig
from analysis.reports import plan_day


def random_case(seed):
    """A small network with every infrastructure feature, and a few trains."""
    rng = random.Random(seed)
    names = [f"S{i}" for i in range(rng.randint(4, 8))]
    graph = RailwayGraph()
    for name in names:
        graph.add_station(
            name, rng.randint(0, 500), rng.randint(0, 500), platforms=rng.choice([1, 2, 3]),
            platform_lengths=rng.choice([None, [400, 400]]), sidings=rng.choice([None, [600]])
        )
    pairs = [(names[rng.randrange(i)], names[i]) for i in range(1, len(names))]
    pairs += [tuple(rng.sample(names, 2)) for _ in range(2)]
    for u, v in pairs:
        graph.add_track(
            u, v, length_km=rng.randint(2, 60), speed_kmh=rng.choice([60, 120]),
            tracks=rng.choice([1, 1, 2, 3]), blocks=rng.choice([1, 3]),
            gradient_permille=rng.choice([0, 0, 12, -12])
        )
    if rng.random() < 0.3:
        graph.close_track(*pairs[0], 0, 3600)
    trains = {
        t: RouteConfig(
            t, rng.sample(names, rng.choice([2, 3])), (0, 0, 0), rng.randrange(0, 3600),
            rng.choice([1, 2, 3]), rng.choice([None, 80.0]), length_m=rng.choice([0, 200, 350])
        )
        for t in range(1, rng.randint(3, 8))
    }
    return graph, trains


@pytest.mark.parametrize("algorithm", sorted(ALGORITHM_REGISTRY))
def test_random_networks_are_valid_and_replayable(algorithm):
    cfg = ConfigManager("data/config.json")
    simulation = cfg.data["simulation"]
    planned = 0
    for seed in range(40):
        graph, trains = random_case(seed)
        engine, events = plan_day(graph, trains, algorithm, cfg)
        assert engine.violations == [], (seed, engine.violations[:3])
        outcome = execute(
            graph, trains, events, Disruption(), simulation["default_safety_margin_seconds"],
            simulation["station_dwell_seconds"], allowance=engine.scheduler.allowance,
            min_turnaround=cfg.data["disruption"]["min_turnaround_seconds"]
        )
        assert not outcome.deadlocked, seed
        assert outcome.departures == [e.start_time for e in events], seed
        assert outcome.arrivals == [e.end_time for e in events], seed
        planned += len(events)
    assert planned > 500
