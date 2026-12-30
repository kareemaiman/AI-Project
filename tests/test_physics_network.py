"""Tests for core/physics.py, core/network.py and core/models.py."""

import math

import pytest

from core.models import RailwayGraph, RouteConfig, ScheduleEvent, TrainAgent
from core.physics import MINIMUM_RATE, gradient_rates, run_seconds


def test_gradient_rates_flat_uphill_downhill():
    assert gradient_rates(0.5, 0.5, 0) == (0.5, 0.5)
    up_accel, up_brake = gradient_rates(0.5, 0.5, 10)
    assert up_accel < 0.5 < up_brake
    down_accel, down_brake = gradient_rates(0.5, 0.5, -10)
    assert down_brake < 0.5 < down_accel
    assert gradient_rates(0.1, 0.5, 100)[0] == MINIMUM_RATE


def test_run_seconds_matches_kinematics():
    assert run_seconds(1000, 10) == 100
    assert run_seconds(1000, 10, 1.0) == 105  # +v/2a
    assert run_seconds(1000, 10, 1.0, 0.5) == 115
    assert run_seconds(50, 10, 1.0, 1.0) == pytest.approx(2 * math.sqrt(50))  # Never reaches 10 m/s


def test_add_station_and_attributes():
    g = RailwayGraph()
    assert not g.add_station("  ", 0, 0)
    assert g.add_station(" A ", 1, 2, platforms=3, sidings=[200], junction=False)
    g.add_station("J", 5, 5, junction=True)
    g.add_station("P", 9, 9, platform_lengths=[300, 100])
    assert g.has_station("A") and g.get_pos("A") == (1, 2) and g.get_pos("nope") == (0, 0)
    assert g.station_tracks("A", 2) == [("platform", math.inf)] * 3 + [("siding", 200.0)]
    assert g.station_tracks("J", 2) == [("through", math.inf)]
    assert g.station_tracks("P", 2) == [("platform", 300.0), ("platform", 100.0)]


def test_add_track_validation_and_defaults(line):
    g = line("AB")
    assert not g.add_track("A", "A") and not g.add_track("A", "Z")
    for bad in ({"length_km": 0}, {"speed_kmh": -1}, {"tracks": 0}, {"blocks": 0}):
        with pytest.raises(ValueError):
            g.add_track("A", "B", **bad)
    edge = g.graph.edges["A", "B"]
    assert (edge["length_km"], edge["speed_kmh"], edge["tracks"], edge["weight"]) == (100, 100, 1, 3600)


def test_gradient_and_directional_run_time(line):
    g = line("AB", gradient_permille=20)
    assert g.gradient("A", "B") == 20 and g.gradient("B", "A") == -20
    assert g.run_time("A", "B", acceleration=0.5, braking=0.5) != g.run_time("B", "A", acceleration=0.5)
    assert g.run_time("A", "B") == 3600
    assert g.run_time("A", "B", max_speed_kmh=50) == 7200


def test_lines_for_direction(line):
    assert line("AB").lines_for("A", "B") == line("AB").lines_for("B", "A") == [0]
    double = line("AB", tracks=2)
    assert double.lines_for("A", "B") == [0] and double.lines_for("B", "A") == [1]
    assert line("AB", tracks=2, bidirectional=True).lines_for("B", "A") == [0, 1]


def test_closures_removal_edges_and_clear(line):
    g = line("ABC")
    g.close_track("A", "B", 1, 2)
    g.close_station("C", 3, 4)
    assert g.closures == [("track", frozenset("AB"), 1, 2), ("station", "C", 3, 4)]
    assert len(g.get_all_edges()) == 2
    assert g.remove_track("A", "B") and not g.remove_track("A", "B")
    assert g.remove_station("C") and not g.remove_station("C")
    g.clear()
    assert not g.cached_pos and not g.get_all_edges() and not g.closures


def test_parse_route():
    g = RailwayGraph()
    for name in ("Port Said", "Port", "Cairo"):
        g.add_station(name, 0, 0)
    assert g.parse_route("Port Said Cairo, Port, Nowhere") == (["Port Said", "Cairo", "Port"], ["Nowhere"])


def test_data_classes():
    evt = ScheduleEvent(1, "A", "B", 0, 10)
    assert evt.line == 0 and not evt.first_of_trip
    agent = TrainAgent(1, (0, 0, 0), "A")
    assert agent.status == "WAITING" and not agent.on_network and not agent.schedule_queue
    cfg = RouteConfig(1, ["A", "B"], (0, 0, 0))
    assert not cfg.runs_once
    assert cfg.trip_stops(0) == ["A", "B"] and cfg.trip_stops(1) == ["B", "A"]
    assert RouteConfig(1, ["A", "B", "A"], (0, 0, 0)).trip_stops(1) == ["A", "B", "A"]
    assert RouteConfig(1, ["A", "B"], (0, 0, 0), repeat="once").runs_once
    assert RouteConfig(1, ["A", "B"], (0, 0, 0), calls={1: {"arrive": 5}}).runs_once
    assert not RouteConfig(1, ["A", "B"], (0, 0, 0), calls={1: {"dwell": 5}}).runs_once
