"""Tests for core/execution.py, analysis/reports.py, analysis/optimiser.py and analysis/calibration.py."""

import random

import pytest

from analysis.calibration import compare, parse_clock, read_observed
from core.execution import Disruption, Outcome, execute
from core.models import RouteConfig, ScheduleEvent
from analysis.optimiser import OptimisationResult, journey_cost, optimise_order, plan_in_order
from analysis.reports import (arrival_delays, capacity_use, plan_day, random_disruption, run_scenario,
                          summarise)

C = (0, 0, 0)


def planned(graph, trains, cfg):
    engine, events = plan_day(graph, trains, "FIRST_FIT", cfg)
    return engine, events


def replay(graph, trains, engine, events, disruption, **kw):
    return execute(graph, trains, events, disruption, 180, 120,
                   allowance=engine.scheduler.allowance, **kw)


def test_replay_without_disruption_equals_plan(line, cfg):
    g = line()
    trains = {1: RouteConfig(1, ["A", "C"], C), 2: RouteConfig(2, ["C", "A"], C)}
    engine, events = planned(g, trains, cfg)
    outcome = replay(g, trains, engine, events, Disruption())
    assert isinstance(outcome, Outcome) and not outcome.deadlocked
    assert outcome.departures == [e.start_time for e in events]
    assert outcome.arrivals == [e.end_time for e in events]


def test_delay_knocks_on_to_the_train_behind(line, cfg):
    g = line("AB")
    trains = {t: RouteConfig(t, ["A", "B"], C, repeat="once") for t in (1, 2)}
    engine, events = planned(g, trains, cfg)
    outcome = replay(g, trains, engine, events, Disruption(departure={1: 1800}))
    delays = arrival_delays(trains, events, outcome)
    assert delays[1][0] > 1000 and delays[2][0] > 1000


def test_closure_and_extra_running(line, cfg):
    g = line("AB")
    trains = {1: RouteConfig(1, ["A", "B"], C, repeat="once")}
    engine, events = planned(g, trains, cfg)
    closed = Disruption(closures=[("track", frozenset("AB"), 0, 5000)])
    assert replay(g, trains, engine, events, closed).departures[0] >= 5000
    shut = Disruption(closures=[("station", "B", 0, 9000)])
    assert replay(g, trains, engine, events, shut).arrivals[0] >= 9000
    slow = Disruption(running={0: 900}, dwell={0: 60})
    assert replay(g, trains, engine, events, slow).arrivals[0] > events[0].end_time


def test_connection_is_held_then_abandoned(line, cfg):
    g = line()
    trains = {
        1: RouteConfig(1, ["A", "B"], C, repeat="once"),
        2: RouteConfig(2, ["B", "C"], C, connections=[{"station": "B", "from_train": 1, "min_transfer": 60}]),
    }
    engine, events = planned(g, trains, cfg)
    onward = next(i for i, e in enumerate(events) if e.train_id == 2)
    held = replay(g, trains, engine, events, Disruption(departure={1: 500}), max_connection_hold=900)
    assert held.departures[onward] > events[onward].start_time and not held.missed_connections
    gone = replay(g, trains, engine, events, Disruption(departure={1: 7200}), max_connection_hold=600)
    assert gone.missed_connections == [(2, "B", 1)]


def test_random_disruption_is_repeatable(cfg):
    events = [ScheduleEvent(1, "A", "B", 0, 1000)]
    settings = cfg.data["disruption"]
    one = random_disruption(events, random.Random(3), settings)
    assert one == random_disruption(events, random.Random(3), settings)
    assert 0 <= one.running[0] <= 50


def test_summaries_and_capacity(line):
    assert summarise([], 300)["punctuality"] == 1.0
    s = summarise([0, 100, 1000], 300)
    assert (s["calls"], s["max_s"]) == (3, 1000) and s["punctuality"] == pytest.approx(2 / 3)
    use = capacity_use(line("AB"), [ScheduleEvent(1, "A", "B", 0, 500)], 1000)
    assert use == {"A - B": 0.5}


def test_run_scenario(line, cfg):
    trains = {1: RouteConfig(1, ["A", "C"], C)}
    result = run_scenario(line(), trains, "FIRST_FIT", cfg, runs=5)
    assert result["runs"] == 5 and result["schedule_violations"] == 0 and result["overall"]["calls"] > 0
    assert result == run_scenario(line(), trains, "FIRST_FIT", cfg, runs=5)


def test_optimiser(line, cfg):
    g = line("AB")
    trains = {1: RouteConfig(1, ["A", "B"], C, priority=3), 2: RouteConfig(2, ["A", "B"], C, priority=1)}
    bad, events = plan_in_order(g, trains, [1, 2], cfg)
    assert bad == journey_cost(trains, events)
    assert journey_cost(trains, []) >= 1e12
    result = optimise_order(g, trains, cfg, iterations=10)
    assert isinstance(result, OptimisationResult) and result.order == [2, 1]
    assert result.cost < bad and result.plans_tried >= 3
    assert result.cost <= min(result.baselines.values())


def test_calibration(tmp_path):
    assert parse_clock("01:02") == 3720 and parse_clock("00:00:05") == 5
    with pytest.raises(ValueError):
        parse_clock("5")
    path = tmp_path / "seen.csv"
    path.write_text("train_id,station,arrival\n1,B,00:10\n1,Z,00:20\n")
    observed = read_observed(str(path))
    result = compare([ScheduleEvent(1, "A", "B", 0, 660)], observed)
    assert result["matched"] == 1 and result["mean_error_s"] == 60 and result["unmatched"] == [(1, "Z")]
    assert compare([], observed)["mean_error_s"] is None
