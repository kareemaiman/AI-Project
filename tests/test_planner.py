"""Tests for the service planner."""

import csv
import shutil
import threading
from pathlib import Path

import pytest

import main
from analysis.lines import Line, Timing
from analysis.plan_check import clock, make_plan, measure, to_trains, write_timetable
from analysis.planner import Search
from analysis.service_model import Demand, Score, Service, score, stations_of
from core.models import RailwayGraph
from core.scenario_format import graph_from_dict, scenario_to_dict, trains_from_dict
from core.scenario_manager import ScenarioManager
from tools import plan as plan_tool
from ui import Controller, MainWindow
from ui.plan_dialog import PlanDialog


@pytest.fixture
def maps(tmp_path):
    for source in Path("data/maps").glob("*.json"):
        shutil.copy(source, tmp_path)
    return tmp_path


def egypt():
    graph, trains, _ = ScenarioManager("data/maps").load_scenario("EGYPT")
    return graph, trains


def test_passenger_figures(line):
    graph = line("ABC")
    demand = Demand(graph)
    assert stations_of(graph) == ["A", "B", "C"]
    through = score(demand, [Service(list("ABC"), [60, 60], [100, 100]),
                             Service(list("CBA"), [60, 60], [100, 100])], detail=True)
    assert through.served == 1 and through.wait == pytest.approx(60) and through.changes == 0
    assert through.ride == pytest.approx((100 * 4 + 200 * 2) / 6) and through.longest == pytest.approx(260)
    split = [Service(["A", "B"], [60], [100]), Service(["B", "A"], [60], [100]),
             Service(["B", "C"], [30], [100]), Service(["C", "B"], [30], [100])]
    rated = score(demand, split, detail=True)
    assert rated.changes == pytest.approx(1 / 3) and rated.served == 1
    half = score(demand, split[:2], detail=True)
    assert half.served == pytest.approx(1 / 3) and half.cost > rated.cost
    graph.demand["C"] = 0
    assert score(Demand(graph), split[:2]).served == 1, "Nobody wants to go to C"
    assert isinstance(through, Score) and score(Demand(RailwayGraph()), []).served == 1


def test_lines_and_limits(line, cfg):
    timing = Timing(line("ABC"), cfg)
    one, four = Line(("A", "B", "C"), 1), Line(("A", "B", "C"), 4)
    assert timing.headway(one) == pytest.approx(4 * timing.headway(four))
    assert timing.one_way(one.stops) == 2 * timing.hop("A", "B")[0] + timing.dwell
    assert timing.path("A", "C") == ["A", "B", "C"]
    assert len(timing.services(one)) == 2
    assert timing.overload([one]) == 0 < timing.overload([Line(one.stops, 40)])


def test_plan_beats_the_current_trains(cfg):
    graph, current = egypt()
    plan = make_plan(graph, cfg, len(current), 4, current)
    assert plan.result.errors == 0 and plan.result.passengers.served == 1
    assert plan.result.passengers.journey < plan.current.passengers.journey
    assert sum(line.trains for line in plan.lines) + plan.idle == len(current) == len(plan.trains) + plan.idle
    assert plan.result.rank >= plan.result.passengers.cost


def test_planned_trains_keep_their_spacing(line, cfg):
    graph = line("ABC", tracks=2)
    timing = Timing(graph, cfg)
    trains = to_trains([Line(("A", "B", "C"), 3)], timing, [(1, 2, 3)])
    gap = timing.headway(Line(("A", "B", "C"), 3))
    assert [t.start_delay for t in trains.values()] == [0, int(gap), int(2 * gap)]
    result = measure(graph, trains, cfg)
    assert result.errors == 0 and result.hold < 60
    assert result.passengers.wait == pytest.approx(gap / 2, rel=0.15), "Trains stay evenly spaced"
    again = trains_from_dict(scenario_to_dict("n", "d", graph, trains), graph)
    assert again[101].layover_s == timing.layover


def test_demand_is_saved_with_the_map():
    data = {"stations": [{"name": "A", "x": 0, "y": 0, "demand": 5}]}
    graph = graph_from_dict(data)
    assert scenario_to_dict("n", "d", graph, {})["stations"][0]["demand"] == 5


def test_search_edges(cfg, line):
    assert make_plan(RailwayGraph(), cfg, 3, 1) is None
    assert make_plan(line("AB"), cfg, 2, 1, stop=lambda: True) is None
    search = Search(line("ABCD"), cfg)
    assert search.run(0, 1) == []
    plans = search.run(3, 1)
    assert plans and all(sum(x.trains for x in p) <= 3 for p in plans)
    seen = set()
    for _ in range(300):
        option = search.neighbour(plans[0], 3)
        if option:
            seen.add(len(option))
            assert 1 <= sum(x.trains for x in option) <= 3
    assert seen


def test_timetable_file(cfg, line, tmp_path):
    plan = make_plan(line("ABC"), cfg, 2, 1)
    write_timetable(tmp_path / "t.csv", plan)
    rows = list(csv.reader((tmp_path / "t.csv").open(encoding="utf-8-sig")))
    assert rows[0][0] == "train" and len(rows) == len(plan.result.events) + 1
    assert clock(90060) == "01:01"


def test_command_line(maps, tmp_path, capsys):
    common = ["--maps", str(maps), "--seconds", "1"]
    out = tmp_path / "out.csv"
    assert plan_tool.main(["egypt", "--trains", "4", "--csv", str(out), "--save", "planned", *common]) == 0
    text = capsys.readouterr().out
    assert "Current:" in text and "Planned:" in text and out.exists() and (maps / "planned.json").exists()
    assert plan_tool.main(["nowhere", *common]) == 1
    assert plan_tool.main(["egypt", "--save", "planned", *common]) == 1
    assert plan_tool.main(["empty", *common]) == 1


def test_dialog(cfg, maps, tmp_path):
    main.create_app()
    ctl = Controller(cfg, str(maps))
    ctl.load_map("EGYPT")
    before = dict(ctl.trains)
    dialog = PlanDialog(ctl)
    assert not dialog.btn_use.isEnabled() and dialog.trains.value() == 5
    dialog.run_in_background = lambda work: dialog._finish(work())
    dialog.seconds.setValue(2)
    dialog.start()
    assert dialog.table.topLevelItemCount() == 7 and "plans" in dialog.status.text() and dialog.lines.count() == len(dialog.plan.lines)
    dialog.ask_path = lambda: str(tmp_path / "x.csv")
    dialog.export()
    assert (tmp_path / "x.csv").exists()
    dialog.ask_path = lambda: str(tmp_path / "no" / "x.csv")
    dialog.export()
    assert "No such file" in dialog.status.text()
    dialog.use()
    assert ctl.trains == dialog.plan.trains
    ctl.undo()
    assert ctl.trains == before
    assert not ctl.apply_plan({})

    dialog._finish(None)
    assert "No plan" in dialog.status.text()
    dialog._finish(RuntimeError("boom"))
    assert "boom" in dialog.status.text()


def test_dialog_thread_and_button(cfg, maps):
    app = main.create_app()
    window = MainWindow(cfg, str(maps))
    window.timer.stop()
    opened = []
    window.run_dialog = opened.append
    window.btn_plan.click()
    dialog = opened[0]
    results = []
    dialog._finish = results.append
    dialog.finished_work.disconnect()
    dialog.finished_work.connect(dialog._finish)

    def broken():
        raise KeyError("x")

    for work in (lambda: None, broken):
        dialog.run_in_background(work)
        for _ in range(500):
            app.processEvents()
            if len(results) > (work is broken):
                break
            threading.Event().wait(0.01)
    assert results[0] is None and isinstance(results[1], KeyError)
    dialog.reject()
    assert dialog.stopped.is_set()
