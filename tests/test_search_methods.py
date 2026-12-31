"""Tests for the planner's variables, search methods and the Planner tab."""

import json

import pytest

import main
from analysis import variables
from analysis.evolution import crossover, evolve
from analysis.lines import Line
from analysis.planner import Search
from analysis.surrogate import Surrogate
from core.config_manager import ConfigManager
from core.scenario_manager import ScenarioManager
from tools import benchmark
from ui import MainWindow
from ui.arabic import ARABIC


@pytest.fixture
def small(cfg):
    for key, value in {"population": 12, "retrain_every": 30, "forest_trees": 5, "hidden_units": 8}.items():
        variables.set_value(cfg, "planner", key, value)
    return cfg


def egypt():
    return ScenarioManager("data/maps").load_scenario("EGYPT")[0]


def test_every_variable_is_configured_and_translated(cfg):
    for v in variables.VARIABLES:
        assert isinstance(v, variables.Variable) and v.low <= variables.value_of(cfg, v) <= v.high, v.key
        assert v.label in ARABIC and v.group in ARABIC
    assert all(label in ARABIC for label in variables.METHODS.values())


def test_saved_settings(cfg, tmp_path):
    path = tmp_path / "s.json"
    variables.load_saved(cfg, path)  # No file yet
    before = variables.snapshot(cfg)
    path.write_text("[1]")
    variables.load_saved(cfg, path)
    assert variables.snapshot(cfg) == before
    variables.apply(cfg, {"planner.population": 9999, "planner.method": "nonsense",
                          "planner.busy_limit": float("nan"), "planner.trains": "x", "planner.seed": 4.6})
    assert cfg.get("planner", "population") == 500 and cfg.get("planner", "seed") == 5
    assert cfg.get("planner", "method") == before["planner.method"]
    variables.set_value(cfg, "planner", "method", "tree")
    variables.save(cfg, path)
    other = ConfigManager()
    variables.load_saved(other, path)
    assert variables.snapshot(other) == variables.snapshot(cfg)


@pytest.mark.parametrize("kind", ["genetic", "tree", "forest", "ann"])
def test_each_method_finds_working_plans(small, kind):
    variables.set_value(small, "planner", "method", kind)
    search = Search(egypt(), small)
    plans = search.search(6, 2.5)
    assert plans and search.rated > 60
    for plan in plans:
        assert sum(line.trains for line in plan) <= 6
    assert search.connected_share(plans[0]) == 1


def test_every_station_is_on_a_candidate_route(cfg):
    graph = ScenarioManager("data/maps").load_scenario("CAIRO_ALEXANDRIA")[0]
    variables.set_value(cfg, "planner", "max_candidates", 10)
    for seed in (1, 2, 3):
        search = Search(graph, cfg, seed)
        assert set().union(*map(set, search.candidates)) == set(search.demand.stations)


def test_unlinked_stations_do_not_block_candidates(cfg, line):
    graph = line("ABC")
    graph.add_station("Island", 500, 500)
    assert all("Island" not in c for c in Search(graph, cfg).candidates)


def test_crossover_and_model(small):
    search = Search(egypt(), small)
    a, b, c = search.candidates[:3]
    for _ in range(50):
        child = crossover(search, (Line(a, 3), Line(b, 2)), (Line(c, 5),), 5)
        assert sum(x.trains for x in child) == 5 and all(x.trains for x in child)
    model = Surrogate("forest", search)
    assert not model.ready()
    for i in range(80):
        plan = (Line(search.candidates[i % len(search.candidates)], 1 + i % 4),)
        model.remember(plan, search.cost(plan))
    assert model.ready() and len(model.pick([(Line(a, 1),), (Line(b, 2),), (Line(c, 3),)], 2)) == 2
    assert len(model.features((Line(a, 1),))) == len(search.demand.stations) + 8
    assert evolve(search, 0, 1) == []
    assert evolve(search, 3, 1, stop=lambda: True)


def test_planner_tab(cfg):
    main.create_app()
    window = MainWindow(cfg)
    window.timer.stop()
    panel = window.planner
    assert window.tabs.count() == 3 and panel.groups["Evolution"][0].isEnabled()
    panel.method.setCurrentIndex(panel.method.findData("local"))
    assert not panel.groups["Evolution"][0].isEnabled()
    panel.method.setCurrentIndex(panel.method.findData("ann"))
    assert cfg.get("planner", "method") == "ann" and panel.groups["Learned models"][0].isEnabled()
    panel.fields["simulation.station_dwell_seconds"].setValue(300)
    saved = json.loads(variables.settings_path.read_text())
    assert saved["simulation.station_dwell_seconds"] == 300 and saved["planner.method"] == "ann"
    window.ctl.play_pause()
    assert window.ctl.engine.scheduler.dwell == 300 and not panel.isEnabled()
    window.ctl.stop()
    window.toggle_language()
    assert window.tabs.tabText(2) == ARABIC["Planner"]
    window.toggle_language()
    opened = []
    window.run_dialog = opened.append
    panel.btn_open.click()
    assert opened
    panel.btn_reset.click()
    assert cfg.get("simulation", "station_dwell_seconds") == 120 and cfg.get("planner", "method") == "genetic"
    assert panel.fields["simulation.station_dwell_seconds"].value() == 120


def test_benchmark(capsys):
    assert benchmark.main(["egypt:4", "--seconds", "1", "--seeds", "1", "--methods", "local"]) == 0
    assert "Local search" in capsys.readouterr().out
    assert benchmark.main(["nowhere:4"]) == 1
