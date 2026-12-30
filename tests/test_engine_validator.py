"""Tests for core/simulation_engine.py and core/schedule_validator.py."""

from core.models import RouteConfig, ScheduleEvent
from core.schedule_validator import ValidationReport, validate_schedule
from core.simulation_engine import SimulationEngine


def start(engine, trains):
    agents, events = {}, []
    assert engine.start(trains, agents, events)
    return agents, events


def test_engine_lifecycle(line, cfg):
    engine = SimulationEngine(line(), cfg)
    assert engine.start({}, {}, []) is False
    engine.set_algorithm("greedy")
    engine.set_algorithm("unknown")
    assert engine.algorithm_name == "GREEDY"
    engine.update_graph(line("AB"))
    assert engine.scheduler.graph is engine.graph
    engine.graph.add_station("C", 200, 0)
    engine.graph.add_track("B", "C")
    agents, events = start(engine, {1: RouteConfig(1, ["A", "C"], (0, 0, 0))})
    assert engine.mode == "RUNNING" and events and not engine.violations
    engine.update_tick(agents, {1: RouteConfig(1, ["A", "C"], (0, 0, 0))}, 600)
    assert agents[1].status == "MOVING" and agents[1].on_network
    engine.reset(agents, events)
    assert engine.mode == "EDITOR" and not agents and not events


def test_shuttle_turns_round_instead_of_jumping(line, cfg):
    trains = {1: RouteConfig(1, ["A", "C"], (0, 0, 0))}
    engine = SimulationEngine(line(), cfg)
    _, events = start(engine, trains)
    for a, b in zip(events, events[1:]):
        assert a.target == b.source
    assert engine.trips_planned[1] > 1


def test_runtime_replanning_and_once_only(line, cfg):
    trains = {
        1: RouteConfig(1, ["A", "B"], (0, 0, 0)),
        2: RouteConfig(2, ["B", "C"], (0, 0, 0), repeat="once"),
    }
    engine = SimulationEngine(line(), cfg)
    agents, events = start(engine, trains)
    booked = engine.scheduling_ops
    for _ in range(2000):
        engine.update_tick(agents, trains, 60)
    assert engine.scheduling_ops > booked
    assert agents[2].status == "ARRIVED" and not agents[2].on_network


def test_unroutable_train_is_parked(line, cfg):
    g = line("AB")
    g.add_station("Z", 500, 0)
    engine = SimulationEngine(g, cfg)
    trains = {1: RouteConfig(1, ["A", "Z"], (0, 0, 0))}
    agents, _ = start(engine, trains)
    assert engine.unroutable_trains == {1}
    engine.update_tick(agents, trains)
    assert not agents[1].on_network


def check(graph, trains, events):
    return validate_schedule(graph, trains, events, 180, 120).violations


def test_report_class():
    assert ValidationReport().ok and not ValidationReport(["x"]).ok


def test_validator_line_direction_and_junction(line):
    g = line("ABC", tracks=2)
    trains = {1: RouteConfig(1, ["A", "B"], (0, 0, 0))}
    wrong = [ScheduleEvent(1, "A", "B", 0, 3656, line=1)]
    assert any("closed to that direction" in v for v in check(g, trains, wrong))
    g.junctions.add("B")
    trains = {1: RouteConfig(1, ["A", "C"], (0, 0, 0))}
    waits = [ScheduleEvent(1, "A", "B", 0, 3700), ScheduleEvent(1, "B", "C", 3900, 7600)]
    assert any("waits at a junction" in v for v in check(g, trains, waits))


def test_validator_timetable_length_siding_closure(line):
    g = line("AB")
    g.platform_lengths["B"] = [100.0]
    g.sidings["B"] = [900.0]
    g.close_track("A", "B", 1000, 2000)
    trains = {1: RouteConfig(1, ["A", "B"], (0, 0, 0), calls={0: {"depart": 500}}, length_m=200)}
    found = check(g, trains, [ScheduleEvent(1, "A", "B", 0, 3656, to_track=1)])
    for text in ("booked departure", "siding", "closed track"):
        assert any(text in v for v in found), (text, found)
    found = check(g, trains, [ScheduleEvent(1, "A", "B", 3000, 6656)])
    assert any("too long" in v for v in found)


def test_validator_missed_connection_and_following(line):
    g = line("ABC", blocks=4)
    trains = {
        1: RouteConfig(1, ["A", "B"], (0, 0, 0)),
        2: RouteConfig(2, ["B", "C"], (0, 0, 0),
                       connections=[{"station": "B", "from_train": 1, "min_transfer": 600}]),
    }
    early = [ScheduleEvent(1, "A", "B", 0, 3656), ScheduleEvent(2, "B", "C", 3700, 7356, from_track=1)]
    assert any("without its connection" in v for v in check(g, trains, early))

    followers = {t: RouteConfig(t, ["A", "B"], (0, 0, 0)) for t in (1, 2)}
    close = [ScheduleEvent(1, "A", "B", 0, 3656), ScheduleEvent(2, "A", "B", 1100, 4756, from_track=1, to_track=1)]
    assert check(g, followers, close) == []
    assert check(line("AB"), followers, close)  # Without blocks this is too close
