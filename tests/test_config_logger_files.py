"""Tests for config_manager, logger, scenario_format, scenario_manager and the generator."""

import json
import logging
import random

import pytest

import core.logger as logger_module
from core.config_manager import FALLBACK_CONFIG, ConfigManager
from core.models import RailwayGraph, RouteConfig
from core.scenario_format import graph_from_dict, scenario_to_dict, trains_from_dict
from core.scenario_manager import ScenarioManager
from generators.map_generator import generate_random_map, generate_random_trains


def test_missing_config_is_generated(tmp_path):
    path = tmp_path / "c.json"
    cfg = ConfigManager(str(path))
    assert path.exists() and cfg.get("simulation", "default_platforms") == 2
    assert cfg.get("nope", "nope", 7) == 7


def test_broken_config_falls_back(tmp_path):
    path = tmp_path / "c.json"
    path.write_text("{not json")
    assert ConfigManager(str(path)).data["window"] == FALLBACK_CONFIG["window"]


def test_partial_config_is_merged_and_helpers(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"colors": {"bg": [1, 2, 3], "odd": [1]}, "preset_train_colors": [[4, 5, 6], [1]]}))
    cfg = ConfigManager(str(path))
    assert cfg.get_color("bg") == (1, 2, 3)
    assert cfg.get_color("odd") == (200, 200, 200)
    assert cfg.get_preset_train_colors() == [(4, 5, 6)]
    assert cfg.load()["colors"]["bg"] == [1, 2, 3]
    cfg.config_path = tmp_path / "saved.json"
    cfg.save_defaults()
    assert json.loads(cfg.config_path.read_text())["window"]
    cfg.config_path = tmp_path  # A folder cannot be written; this must not raise
    cfg.save_defaults()


def test_logger_is_a_singleton(tmp_path, monkeypatch):
    original = logging.getLogger("SmartRail").handlers[:]
    monkeypatch.setattr(logger_module, "_LOGGER", None)
    log = logger_module.setup_logger(str(tmp_path / "x.log"), "DEBUG")
    assert logger_module.setup_logger() is log is logger_module.get_logger()
    log.debug("hello")
    assert "hello" in (tmp_path / "x.log").read_text()
    monkeypatch.setattr(logger_module, "_LOGGER", None)
    assert logger_module.setup_logger(str(tmp_path)) is not None  # Unwritable log file
    log.handlers[:] = original


FULL_MAP = {
    "km_per_unit": 2.0,
    "stations": [
        {"name": "A", "x": 0, "y": 0, "platforms": 3},
        {"name": "J", "x": 50, "y": 0, "junction": True},
        {"name": "B", "x": 100, "y": 0, "platform_lengths_m": [300], "sidings_m": [500]},
    ],
    "tracks": [
        {"from": "J", "to": "A", "tracks": 2, "blocks": 3, "gradient_permille": 5, "speed_kmh": 80},
        ["J", "B"],
    ],
    "closures": [{"track": ["A", "J"], "from_min": 1, "to_min": 2}, {"station": "B", "from_min": 3, "to_min": 4}],
    "trains": [
        {"id": 1, "stops": ["A", "B"], "start_delay_min": 2, "length_m": 100, "repeat": "once",
         "max_speed_kmh": 90, "calls": [{"stop_index": 1, "arrive_min": 90, "dwell_min": 3}],
         "connections": [{"station": "A", "from_train": 2, "min_transfer_min": 5}]},
        {"id": 2, "stops": ["B", "A"], "start_delay": 1},
        {"id": 3, "stops": ["A", "Atlantis"]},
    ],
}


def test_map_format_round_trip():
    graph = graph_from_dict(FULL_MAP)
    trains = trains_from_dict(FULL_MAP, graph)
    assert set(trains) == {1, 2} and trains[2].start_delay == 60
    assert trains[1].calls == {1: {"arrive": 5400, "dwell": 180}}
    assert trains[1].connections == [{"station": "A", "from_train": 2, "min_transfer": 300}]
    assert graph.gradient("A", "J") == -5 and graph.gradient("J", "A") == 5

    again = scenario_to_dict("n", "d", graph, trains)
    graph2 = graph_from_dict(again)
    assert trains_from_dict(again, graph2) == trains
    assert graph2.gradient("J", "A") == 5 and graph2.closures == graph.closures
    assert dict(graph2.graph.edges["A", "J"]) == dict(graph.graph.edges["A", "J"])
    assert (graph2.junctions, graph2.sidings, graph2.platform_lengths) == ({"J"}, {"B": [500.0]}, {"B": [300.0]})


def test_scenario_manager(tmp_path):
    empty = ScenarioManager(str(tmp_path))
    assert empty.load_scenario("x")[2] == "No maps found."
    ok, message = empty.save_scenario(" My Map! ", graph_from_dict(FULL_MAP), {})
    assert ok and empty.scan_scenarios() == ["MYMAP"], message
    assert empty.load_scenario("unknown")[2] == "Loaded MYMAP"
    assert empty.save_scenario("!!!", RailwayGraph(), {})[0]
    assert (tmp_path / "custom_map.json").exists()
    (tmp_path / "bad.json").write_text("{")
    empty.scan_scenarios()
    assert empty.load_scenario("BAD")[2].startswith("Error loading")
    (tmp_path / "custom_map.json").unlink()
    (tmp_path / "custom_map.json").mkdir()
    assert empty.save_scenario("custom_map", RailwayGraph(), {})[0] is False


def test_shipped_maps_load():
    manager = ScenarioManager("data/maps")
    for name in ("EGYPT", "HUB", "LONDON"):
        graph, trains, _ = manager.load_scenario(name)
        assert graph.cached_pos and trains


@pytest.mark.parametrize("size", [1, 2, 8, 14])
def test_random_generator(size):
    random.seed(size)
    graph, trains = generate_random_map(size)
    assert len(graph.cached_pos) <= size
    if len(graph.cached_pos) >= 2:
        import networkx as nx
        assert nx.is_connected(graph.graph) and trains
        assert all(len(t.stops) >= 2 for t in trains.values())
    assert generate_random_trains(RailwayGraph()) == {}
