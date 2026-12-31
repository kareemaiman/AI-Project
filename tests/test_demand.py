"""Tests for station demand, full trains and the demand editor."""

import numpy as np
import pytest

import main
from analysis.crowding import crowding, node_flows
from analysis.service_model import Demand, Service, score
from core.scenario_manager import ScenarioManager
from tools import plan as plan_tool
from ui import Controller, MainWindow
from ui.demand_dialog import DemandDialog
from ui.plan_dialog import PlanDialog


def settings(daily, capacity=100, peak=1.0):
    return {"daily_passengers": daily, "train_capacity": capacity, "peak_factor": peak,
            "left_behind_minutes": 60}


def shuttle(per_day):
    return [Service(list("ABC"), [60, 60], [100, 100], per_day),
            Service(list("CBA"), [60, 60], [100, 100], per_day)]


def test_riders_are_handed_back_along_their_path():
    distance = np.array([[0.0, 1.0, 2.0, np.inf]])
    previous = np.array([[-9999, 0, 1, -9999]])
    flow = node_flows(distance, previous, np.array([[0.0, 3.0, 4.0, 5.0]]))
    assert flow[0].tolist() == [7.0, 7.0, 4.0, 0.0]
    assert crowding(flow, previous, [(0, 3, 5.0)], 1.0) == (2.0, 1.4)
    assert crowding(flow, previous, [(0, 1, 5.0), (0, 3, 0.0)], 1.0) == (0.0, 0.0)


def test_trains_fill_up(line):
    graph = line("ABC")
    # Six pairs of equal weight: each section carries two of them in each direction.
    fits = score(Demand(graph, settings=settings(600)), shuttle(2))
    assert fits.left == 0 and fits.busiest == pytest.approx(1.0)
    full = score(Demand(graph, settings=settings(1200)), shuttle(2))
    assert full.busiest == pytest.approx(2.0) and full.left == pytest.approx(1 / 3)
    assert full.cost == pytest.approx(fits.cost + 3600 / 3)
    assert score(Demand(graph, settings=settings(600, peak=2.0)), shuttle(2)).left > 0
    free = score(Demand(graph), shuttle(2))
    assert free.busiest == 0 and free.cost == pytest.approx(fits.cost)


def test_busy_stations_draw_the_riders(line):
    graph = line("ABC")
    graph.demand.update({"A": 10, "B": 10})
    uneven = score(Demand(graph, settings=settings(1200)), shuttle(6), detail=True)
    assert uneven.busiest > score(Demand(line("ABC"), settings=settings(1200)), shuttle(6)).busiest


def test_editor(cfg, tmp_path):
    main.create_app()
    ctl = Controller(cfg, "data/maps")
    ctl.load_map("EGYPT")
    dialog = DemandDialog(ctl)
    assert len(dialog.fields) == 15
    dialog.fields["Cairo"].setValue(9)
    dialog.apply()
    assert ctl.graph.demand == {"Cairo": 9.0} and ctl.unsaved and ctl.can_undo
    assert not ctl.set_demand({"Cairo": 9.0})
    again = DemandDialog(ctl)
    assert again.fields["Cairo"].value() == 9
    again.equalise()
    again.apply()
    assert ctl.graph.demand == {}
    ctl.undo()
    assert ctl.graph.demand == {"Cairo": 9.0}


def test_results_show_crowding(cfg, capsys):
    main.create_app()
    window = MainWindow(cfg)
    window.timer.stop()
    opened = []
    window.run_dialog = opened.append
    window.planner.btn_demand.click()
    assert isinstance(opened[0], DemandDialog)
    window.planner.fields["planner.daily_passengers"].setValue(500000)
    dialog = PlanDialog(window.ctl)
    dialog.run_in_background = lambda work: dialog._finish(work())
    dialog.seconds.setValue(2)
    dialog.start()
    assert dialog.table.topLevelItemCount() == 9 and dialog.plan.result.passengers.busiest > 0
    assert plan_tool.main(["egypt", "--trains", "4", "--seconds", "1", "--passengers", "500000"]) == 0
    assert "do not fit" in capsys.readouterr().out
    graph = ScenarioManager("data/maps").load_scenario("EGYPT")[0]
    assert Demand(graph, settings=settings(5)).daily == 5
