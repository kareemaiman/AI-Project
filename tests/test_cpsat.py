"""Tests for analysis/cpsat.py and analysis/cpsat_rules.py (skipped without OR-Tools)."""

import pytest

pytest.importorskip("ortools")

from ortools.sat.python import cp_model

from analysis.cpsat import ExactResult, Section, solve_exact
from analysis.cpsat_rules import _ceil_div, add_line_rules, add_station_rules
from core.models import RouteConfig
from test_random_networks import random_case

C = (0, 0, 0)


def test_priority_train_goes_first(line, cfg):
    trains = {1: RouteConfig(1, ["A", "B"], C, priority=3), 2: RouteConfig(2, ["A", "B"], C, priority=1)}
    result = solve_exact(line("AB"), trains, cfg, 10)
    assert isinstance(result, ExactResult) and result.optimal
    assert result.cost < result.baseline and result.bound == pytest.approx(result.cost)
    assert result.events[0].train_id == 2


def test_timetable_connection_closure_and_blocks(line, cfg):
    graph = line("ABC", blocks=3)
    graph.close_track("A", "B", 0, 1000)
    graph.close_station("C", 0, 500)
    trains = {
        1: RouteConfig(1, ["A", "C"], C, calls={0: {"depart": 1500}}),
        2: RouteConfig(2, ["B", "C"], C, connections=[{"station": "B", "from_train": 1, "min_transfer": 300}]),
    }
    events = solve_exact(graph, trains, cfg, 10).events
    first = {(e.train_id, e.source): e for e in events}
    assert first[(1, "A")].start_time >= 1500
    assert first[(2, "B")].start_time >= first[(1, "A")].end_time + 300


def test_rejects_unplannable_input(line, cfg):
    graph = line("AB")
    graph.add_station("Island", 900, 0)
    with pytest.raises(ValueError):
        solve_exact(graph, {1: RouteConfig(1, ["A", "Island"], C)}, cfg, 5)


def test_never_worse_than_first_fit_on_random_networks(cfg):
    solved = 0
    for seed in range(25):
        graph, trains = random_case(seed)
        try:
            result = solve_exact(graph, trains, cfg, 10)  # Raises if the validator objects
        except ValueError:
            continue
        assert result.cost <= result.baseline, seed
        assert result.bound <= result.cost + 1e-6, seed
        solved += 1
    assert solved >= 15


def test_rule_builders(line):
    model = cp_model.CpModel()
    value = model.NewConstant(10)
    third = _ceil_div(model, value, 3, 100, "q")
    times = [model.NewIntVar(0, 100, n) for n in "abcd"]
    on = model.NewConstant(1)
    users = [Section(t, "A", "B", times[2 * t], times[2 * t + 1], {0: on}, {}, {}) for t in (0, 1)]
    for s in users:
        model.Add(s.arrive - s.depart == 10)
    add_line_rules(model, line("AB"), users, 5, 100)
    add_station_rules(model, line("AB"), [(t, "A", times[2 * t], times[2 * t + 1], {0: on}) for t in (0, 1)], 100)
    model.Minimize(times[1] + times[3])
    solver = cp_model.CpSolver()
    assert solver.Solve(model) == cp_model.OPTIMAL
    assert solver.Value(third) == 4 and solver.ObjectiveValue() == 10 + 25
