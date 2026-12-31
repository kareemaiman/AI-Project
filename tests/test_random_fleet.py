"""Tests for random trains and routes."""

import shutil
from pathlib import Path

import pytest
from PySide6.QtWidgets import QDialog

import main
from core.models import RailwayGraph
from core.scenario_manager import ScenarioManager
from generators import RoutesTooLong, generate_random_trains
from tools.check_schedules import run_and_validate
from ui import Controller, MainWindow
from ui.fleet_dialog import FleetDialog


@pytest.fixture
def maps(tmp_path):
    for source in Path("data/maps").glob("*.json"):
        shutil.copy(source, tmp_path)
    return tmp_path


@pytest.mark.parametrize("name", ["EGYPT", "HUB", "CAIRO_ALEXANDRIA"])
def test_routes_keep_to_the_limits(name):
    graph, _, _ = ScenarioManager("data/maps").load_scenario(name)
    trains = generate_random_trains(graph, 12, 3, 4, [(1, 2, 3)], first_id=101)
    assert list(trains) == list(range(101, 113))
    for train in trains.values():
        assert 3 <= len(train.stops) <= 4 and len(set(train.stops)) == len(train.stops)
        assert not set(train.stops) & graph.junctions and train.priority in (1, 2, 3)


def test_routes_can_be_run(cfg):
    graph, _, _ = ScenarioManager("data/maps").load_scenario("EGYPT")
    report = run_and_validate(graph, generate_random_trains(graph, 10, 2, 6), "FIRST_FIT", cfg, days=1)
    assert report.ok, report.violations[:3]


def test_impossible_requests(line):
    with pytest.raises(RoutesTooLong) as caught:
        generate_random_trains(line("ABC"), 2, 4, 6)
    assert caught.value.longest == 3
    assert generate_random_trains(RailwayGraph(), 3) == {}
    lonely = RailwayGraph()
    lonely.add_station("A", 0, 0)
    lonely.add_station("B", 9, 9)
    with pytest.raises(RoutesTooLong):
        generate_random_trains(lonely, 1)


def test_controller(cfg, maps):
    main.create_app()
    ctl = Controller(cfg, str(maps))
    messages = []
    ctl.message.connect(messages.append)
    ctl.load_map("EGYPT")
    before = dict(ctl.trains)
    assert ctl.random_trains(7, 2, 4) and len(ctl.trains) == 7
    ctl.undo()
    assert ctl.trains == before
    assert not ctl.random_trains(3, 50, 60) and "longest route" in messages[-1] and ctl.trains == before
    ctl.play_pause()
    assert not ctl.random_trains(3, 2, 4)
    ctl.stop()

    assert ctl.random_map(5, 6, 8) and ctl.scenario_name == "RANDOM"
    assert len(ctl.trains) == 5 and all(6 <= len(t.stops) <= 8 for t in ctl.trains.values())
    graph = ctl.graph
    assert not ctl.random_map(2, 90, 99) and ctl.graph is graph
    ctl.graph.clear()
    assert not ctl.random_trains(2, 2, 3) and "two stations" in messages[-1]


def test_dialog_and_buttons(cfg, maps, monkeypatch):
    main.create_app()
    dialog = FleetDialog(60, (8, 2, 5), "note")
    dialog.low.setValue(7)
    assert dialog.values() == (8, 7, 7)
    dialog.high.setValue(3)
    assert dialog.values() == (8, 3, 3)

    window = MainWindow(cfg, str(maps))
    window.timer.stop()
    window.confirm = lambda text: True
    monkeypatch.setattr(FleetDialog, "exec", lambda self: QDialog.Accepted)
    window.trains.fleet_values = (4, 2, 3)
    window.trains.btn_random.click()
    assert window.trains.list.count() == 4
    window.btn_random.click()
    assert window.ctl.scenario_name == "RANDOM" and len(window.ctl.trains) == 4

    monkeypatch.setattr(FleetDialog, "exec", lambda self: QDialog.Rejected)
    trains = window.ctl.trains
    window.trains.btn_random.click()
    window.btn_random.click()
    assert window.ctl.trains is trains and window.trains.fleet_values == (4, 2, 3)
    window.ctl.unsaved = False
