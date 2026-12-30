"""Tests for the scheduler classes and pathfinders."""

import pytest

from algorithms import ALGORITHM_REGISTRY, PATHFINDING_REGISTRY, BaseScheduler
from algorithms.bfs import bfs_path
from algorithms.dfs import dfs_path
from algorithms.dijkstra import dijkstra_path
from algorithms.dynamic_reroute import DynamicRerouteScheduler
from algorithms.floyd_warshall import floyd_warshall_all_pairs, reconstruct_floyd_path
from algorithms.greedy import GreedyScheduler
from algorithms.priority_edf import PriorityEDFScheduler
from algorithms.route_search import Call
from core.models import RailwayGraph, RouteConfig

COLOR = (0, 0, 0)


@pytest.mark.parametrize("finder", [bfs_path, dfs_path, dijkstra_path])
def test_pathfinders(finder, line):
    g = line("ABC")
    g.add_station("Z", 999, 0)
    assert finder(g, "A", "C") == ["A", "B", "C"]
    assert finder(g, "A", "A") == ["A"]
    assert finder(g, "A", "Z") == [] and finder(g, "A", "missing") == []


def test_floyd_warshall(line):
    g = line("ABC")
    distance, hop = floyd_warshall_all_pairs(g)
    assert distance[("A", "C")] == 7200
    assert reconstruct_floyd_path(hop, "A", "C") == ["A", "B", "C"]
    assert reconstruct_floyd_path(hop, "A", "Z") == []
    assert set(PATHFINDING_REGISTRY) == {"DIJKSTRA", "BFS", "DFS"}


@pytest.mark.parametrize("name", sorted(ALGORITHM_REGISTRY))
def test_every_solver_books_and_resets(name, line):
    g = line("ABC")
    g.close_station("C", 0, 10)
    solver = ALGORITHM_REGISTRY[name](g)
    assert isinstance(solver, BaseScheduler)
    events, retries, latency = solver.schedule_route(1, ["A", "C"], COLOR, 0)
    assert [(e.source, e.target) for e in events] == [("A", "B"), ("B", "C")]
    assert events[0].first_of_trip and events[-1].last_of_trip and latency >= 0
    assert solver.arrivals[(1, "C")] == events[-1].end_time
    solver.cleanup_old_reservations(10 ** 9)
    assert not solver.table.reservations
    solver.reset()
    assert not solver.arrivals and solver.table.closed  # Planned closures survive


def test_schedule_route_is_abstract(line):
    assert "schedule_route" in BaseScheduler.__abstractmethods__
    with pytest.raises(TypeError):
        BaseScheduler(line())


def test_base_helpers(line):
    g = line("ABC")
    solver = GreedyScheduler(g)
    assert solver.step_delay == 120 and solver.min_headway == 180
    assert solver.max_speed(1) is None
    assert solver.resolve_paths(["A", "C"]) == [["A", "B", "C"]]
    configs = [RouteConfig(1, ["A", "B"], COLOR), RouteConfig(2, ["A", "B"], COLOR)]
    assert solver.preference(configs) == configs
    configs[0].connections = [{"station": "B", "from_train": 2}]
    assert [c.train_id for c in solver.planning_order(configs)] == [2, 1]
    assert solver._run_times(1)("A", "B", True, True) > 3600


def test_call_requirements_timetable_and_connections(line):
    solver = GreedyScheduler(line("ABC"))
    assert solver.call_requirements(9, ["A", "B"]) == [Call(120, 0), Call(120, 0)]
    profile = RouteConfig(
        1, ["A", "B", "C"], COLOR, calls={1: {"dwell": 60, "depart": 500}},
        connections=[{"station": "A", "from_train": 2, "min_transfer": 300}]
    )
    solver.profiles[1] = profile
    assert solver.call_requirements(1, ["A", "B", "C"]) is None  # Feeder not booked yet
    solver.arrivals[(2, "A")] = 1000
    assert solver.call_requirements(1, ["A", "B", "C"]) == [Call(120, 1300), Call(60, 500), Call(120, 0)]


def test_connection_holds_the_departure(line):
    solver = ALGORITHM_REGISTRY["FIRST_FIT"](line("ABC"))
    feeder = solver.schedule_route(1, ["A", "B"], COLOR, 0)[0]
    solver.profiles[2] = RouteConfig(
        2, ["B", "C"], COLOR, connections=[{"station": "B", "from_train": 1, "min_transfer": 600}]
    )
    onward = solver.schedule_route(2, ["B", "C"], COLOR, 0)[0]
    assert onward[0].start_time >= feeder[-1].end_time + 600


def test_priority_edf(line):
    solver = PriorityEDFScheduler(line())
    assert solver.min_headway == 150
    configs = [RouteConfig(1, ["A", "B"], COLOR, priority=3), RouteConfig(2, ["A", "B"], COLOR, priority=1)]
    assert [c.train_id for c in solver.preference(configs)] == [2, 1]


def test_reroute_takes_the_free_alternative():
    g = RailwayGraph()
    for name, x, y in [("A", 0, 0), ("B", 100, 0), ("C", 200, 0), ("D", 100, 60)]:
        g.add_station(name, x, y)
    for pair in ("AB", "BC", "AD", "DC"):
        g.add_track(*pair)
    solver = DynamicRerouteScheduler(g)
    assert len(solver._get_k_shortest_paths("A", "C")) == 2
    assert solver._get_k_shortest_paths("A", "nope") == []
    solver.table.reserve("A", "B", 0, 50_000, 99)
    events, _, _ = solver.schedule_route(1, ["A", "C"], COLOR, 0)
    assert events[0].target == "D"
