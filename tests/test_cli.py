"""Tests for the command-line tools."""

import json

import pytest

from tools import check_schedules
from tools import import_map
from tools import optimise
from tools import simulate
from tools import validate
from core.config_manager import ConfigManager


def test_check_schedules(monkeypatch, capsys, cfg):
    graph, trains = simulate.load_map("hub", cfg)
    report = check_schedules.run_and_validate(graph, trains, "FIRST_FIT", cfg)
    assert report.ok
    monkeypatch.setattr("sys.argv", ["check_schedules.py", "--days", "2"])
    assert check_schedules.main() == 0
    out = capsys.readouterr().out
    assert "EGYPT" in out and "FAIL" not in out


def test_simulate(tmp_path, capsys):
    target = tmp_path / "r.json"
    assert simulate.main(["hub", "data/maps/london.json", "--runs", "3", "--json", str(target),
                          "--close", "Waterloo,0,30"]) == 0
    assert set(json.loads(target.read_text())) == {"hub", "data/maps/london.json"}
    assert "punctual arrivals" in capsys.readouterr().out
    graph, trains = simulate.load_map("egypt", ConfigManager("data/config.json"))
    assert graph.cached_pos and trains
    assert simulate.parse_closure("A,B,1,2") == ("track", frozenset("AB"), 60, 120)
    assert simulate.parse_closure("A,1,2") == ("station", "A", 60, 120)
    with pytest.raises(ValueError):
        simulate.parse_closure("A")


def test_format_report_shows_problems():
    text = simulate.format_report("m", {
        "algorithm": "X", "runs": 1, "capacity_use": {"a - b": 0.5},
        "overall": {"punctuality": 1.0, "calls": 1, "mean_s": 0, "p95_s": 0, "max_s": 0},
        "unroutable_trains": [3], "schedule_violations": 2,
        "missed_connections_per_day": 1.0, "deadlocked_days": 1,
    })
    for part in ("COULD NOT BE PLANNED", "SCHEDULE ERRORS", "missed connections", "circular wait"):
        assert part in text


def test_optimise(capsys):
    assert optimise.main(["hub", "--iterations", "3"]) == 0
    assert "best found" in capsys.readouterr().out


def test_validate(tmp_path, capsys):
    seen = tmp_path / "seen.csv"
    seen.write_text("train_id,station,arrival\n201,NorthA,02:00\n")
    assert validate.main(["hub", str(seen)]) == 0
    assert "mean absolute error" in capsys.readouterr().out
    seen.write_text("train_id,station,arrival\n999,Nowhere,02:00\n")
    assert validate.main(["hub", str(seen)]) == 1


def test_import_map(tmp_path, capsys):
    from test_importers import gtfs_folder, osm_file
    target = tmp_path / "out.json"
    assert import_map.main(["osm", str(osm_file(tmp_path)), str(target)]) == 0
    assert import_map.main(["osm", str(osm_file(tmp_path)), str(target)]) == 1  # Will not overwrite
    feed = tmp_path / "feed"
    feed.mkdir()
    assert import_map.main(["gtfs", str(gtfs_folder(feed)[0]), str(target), "--force"]) == 0
    rail = tmp_path / "n.xml"
    rail.write_text("<railml/>")
    assert import_map.main(["railml", str(rail), str(target), "--force"]) == 0
    assert json.loads(target.read_text())["stations"] == []


def test_optimise_exact_and_empty_map(capsys, monkeypatch):
    assert optimise.main(["empty"]) == 1
    pytest.importorskip("ortools")
    assert optimise.main(["london", "--exact", "--seconds", "10"]) == 0
    assert "CP-SAT" in capsys.readouterr().out
    monkeypatch.setitem(__import__("sys").modules, "analysis.cpsat", None)  # As if not installed
    assert optimise.main(["london", "--exact"]) == 1
    assert "requirements-exact" in capsys.readouterr().out


def test_shipped_cairo_map_is_usable(cfg):
    graph, trains = simulate.load_map("cairo_alexandria", cfg)
    assert not trains and len(graph.cached_pos) > 100
    import networkx as nx
    km = nx.shortest_path_length(graph.graph, "Ramses Station", "Misr Train Station", "length_km")
    assert 200 < km < 220
