"""Tests for the Qt interface, run headless."""

import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QCloseEvent, QColor, QHelpEvent, QMouseEvent, QWheelEvent
from PySide6.QtWidgets import QColorDialog, QDialog, QInputDialog, QMessageBox

import main
from core.models import ScheduleEvent
from ui import Controller, MainWindow, apply_theme
from ui.map_view import MapView
from ui.theme import qcolor, stylesheet
from ui.timeline import Timeline, TimelineCanvas, clock_text, day_pieces
from ui.live_panel import LivePanel
from ui.train_panel import TrainPanel, button, dot_icon


@pytest.fixture
def qapp(cfg):
    application = main.create_app()
    apply_theme(application, cfg)
    return application


@pytest.fixture
def maps(tmp_path):
    for source in Path("data/maps").glob("*.json"):
        shutil.copy(source, tmp_path)
    return tmp_path


@pytest.fixture
def window(qapp, cfg, maps):
    """A shown window that saves into a temporary folder and never blocks on a dialog."""
    win = MainWindow(cfg, str(maps))
    win.timer.stop()
    win.confirm = win.trains.confirm = lambda text: True
    win.trains.ask_fleet = lambda note="": (6, 2, 4)
    win.show()
    qapp.processEvents()
    yield win
    win.ctl.unsaved = False
    win.close()


def mouse(view, kind, point, button=Qt.LeftButton):
    held = Qt.NoButton if kind == QEvent.MouseButtonRelease else button
    event = QMouseEvent(kind, point, view.mapToGlobal(point), button, held, Qt.NoModifier)
    {QEvent.MouseButtonPress: view.mousePressEvent, QEvent.MouseMove: view.mouseMoveEvent,
     QEvent.MouseButtonRelease: view.mouseReleaseEvent}[kind](event)


def press(view, point, button=Qt.LeftButton):
    mouse(view, QEvent.MouseButtonPress, point, button)
    mouse(view, QEvent.MouseButtonRelease, point, button)


def at(view, name):
    return view.to_screen(*view.ctl.graph.get_pos(name))


def test_theme(cfg, qapp):
    assert qcolor(cfg, "accent", 10).alpha() == 10
    assert qcolor(cfg, "accent").name() in stylesheet(cfg)


def test_controller_maps_and_editing(qapp, cfg, maps):
    ctl = Controller(cfg, str(maps))
    messages = []
    ctl.message.connect(messages.append)
    ctl.load_map("hub")
    assert ctl.scenario_name == "HUB" and ctl.editing and ctl.state == "stopped" and not ctl.unsaved
    assert "HUB" in ctl.map_names()

    assert ctl.add_station("Newtown", 10.4, 20.6) and ctl.graph.get_pos("Newtown") == (10, 21)
    assert not ctl.add_station("Newtown", 0, 0) and ctl.graph.get_pos("Newtown") == (10, 21)
    assert not ctl.add_station("  ", 0, 0)
    other = next(iter(ctl.graph.cached_pos))
    assert ctl.add_track("Newtown", other)
    ctl.graph.graph.edges["Newtown", other]["tracks"] = 2
    assert not ctl.add_track(other, "Newtown") and ctl.graph.graph.edges["Newtown", other]["tracks"] == 2
    ctl.delete_track("Newtown", other)
    assert not ctl.graph.graph.has_edge("Newtown", other)
    ctl.delete_station("Newtown")
    assert not ctl.graph.has_station("Newtown") and ctl.unsaved

    assert ctl.map_exists("Hub!") and not ctl.map_exists("fresh")
    assert ctl.save_map("fresh") and ctl.scenario_name == "FRESH" and not ctl.unsaved
    assert (maps / "fresh.json").exists()
    ctl.random_map()
    assert ctl.scenario_name == "RANDOM" and ctl.unsaved and messages


def test_controller_trains(qapp, cfg, maps):
    ctl = Controller(cfg, str(maps))
    ctl.load_map("EGYPT")
    assert ctl.next_train_id() == 106
    assert ctl.save_train(7, ["Cairo", "Suez"], (1, 2, 3), 3, 9)
    assert (ctl.trains[7].start_delay, ctl.trains[7].priority, ctl.selected_train) == (180, 3, 7)
    ctl.trains[7].calls = {1: {"dwell": 9}}
    ctl.save_train(7, ["Cairo", "Suez"], (1, 2, 3), 5, 1)
    assert ctl.trains[7].calls == {1: {"dwell": 9}}, "Timetable kept while the route is the same"
    ctl.save_train(7, ["Cairo", "Tanta"], (1, 2, 3), 5, 1)
    assert ctl.trains[7].calls == {}
    assert not ctl.save_train(8, ["Cairo"], (1, 1, 1), 0, 2)
    assert not ctl.save_train(8, ["Cairo", "Atlantis"], (1, 1, 1), 0, 2)
    ctl.select_train(None)
    ctl.delete_train(7)
    assert 7 not in ctl.trains
    ctl.clear_trains()
    assert not ctl.trains


def test_controller_simulation(qapp, cfg, maps):
    ctl = Controller(cfg, str(maps))
    ctl.load_map("EGYPT")
    ctl.set_algorithm("GREEDY")
    ctl.set_speed(99.0)
    assert not ctl.advance_frame()
    ctl.play_pause()
    assert ctl.state == "running" and ctl.engine.algorithm_name == "GREEDY"
    assert ctl.advance_frame() and ctl.engine.sim_time == 600, "Capped at ten minutes per frame"
    ctl.set_algorithm("FIRST_FIT")
    assert ctl.engine.algorithm_name == "GREEDY", "Changing scheduler mid-run would lose bookings"
    assert not ctl.save_train(7, ["Cairo", "Suez"], (1, 1, 1), 0, 2)
    assert not ctl.add_station("Late", 0, 0)
    ctl.play_pause()
    assert ctl.state == "paused" and not ctl.advance_frame()
    ctl.stop()
    assert ctl.editing and not ctl.train_agents

    messages = []
    ctl.message.connect(messages.append)
    ctl.clear_trains()
    ctl.play_pause()
    assert ctl.editing and "Add a train" in messages[-1]
    ctl.add_station("Island", 0, 0)
    ctl.save_train(1, ["Cairo", "Island"], (1, 1, 1), 0, 2)
    ctl.play_pause()
    assert "No route" in messages[-1]


def test_map_tools(window):
    view, ctl = window.map, window.ctl
    assert isinstance(view, MapView)
    assert view.station_at(at(view, "Cairo")) == "Cairo"
    middle = (at(view, "Aswan") + at(view, "Luxor")) / 2
    assert set(view.track_at(middle)) == {"Aswan", "Luxor"}
    assert view.track_at(QPointF(2, 2)) is None
    x, y = view.to_world(view.to_screen(5, 6))
    assert (round(x, 6), round(y, 6)) == (5, 6)

    empty = QPointF(30, 200)
    view.ask_name = lambda: "Giza"
    window.set_tool("station")
    press(view, empty)
    assert ctl.graph.has_station("Giza")

    window.set_tool("link")
    press(view, at(view, "Giza"))
    mouse(view, QEvent.MouseMove, at(view, "Cairo"), Qt.NoButton)
    view.grab()
    press(view, at(view, "Cairo"))
    assert ctl.graph.graph.has_edge("Giza", "Cairo")
    press(view, at(view, "Giza"))
    press(view, empty + QPointF(50, 50), Qt.RightButton)
    assert view.link_from is None

    window.set_tool("delete")
    press(view, middle)
    assert not ctl.graph.graph.has_edge("Aswan", "Luxor")
    press(view, at(view, "Giza"))
    assert not ctl.graph.has_station("Giza")

    window.set_tool("select")
    before = QPointF(view.offset)
    mouse(view, QEvent.MouseButtonPress, empty)
    mouse(view, QEvent.MouseMove, empty + QPointF(20, 10))
    mouse(view, QEvent.MouseButtonRelease, empty + QPointF(20, 10))
    assert view.offset - before == QPointF(20, 10)
    mouse(view, QEvent.MouseButtonPress, empty, Qt.MiddleButton)
    mouse(view, QEvent.MouseButtonRelease, empty, Qt.MiddleButton)


def test_map_view_scaling_labels_and_notices(window):
    view = window.map
    anchor = at(view, "Cairo")
    view.wheelEvent(QWheelEvent(anchor, view.mapToGlobal(anchor), QPoint(0, 0), QPoint(0, 120),
                                Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
    assert view.station_at(anchor) == "Cairo", "Zooming keeps the point under the cursor"
    view.zoom(0.5)
    view.fit()
    areas = list(view.label_areas(view.fontMetrics()).values())
    assert areas and not any(a.intersects(b) for i, a in enumerate(areas) for b in areas[i + 1:])
    view.show_message("Hello")
    assert view.toast.isVisible() and view.toast.text() == "Hello"
    view.resize(500, 400)
    window.ctl.graph.clear()
    view.fit()
    view.refresh()
    assert view.scale == 1.0 and not view.grab().isNull()


def test_station_name_dialog(window, monkeypatch):
    monkeypatch.setattr(QInputDialog, "exec", lambda self: self.setTextValue("Typed") or QDialog.Accepted)
    assert window.map._ask_station_name() == "Typed"
    assert window.ask_save_name() == "Typed"
    monkeypatch.setattr(QInputDialog, "exec", lambda self: QDialog.Rejected)
    assert window.map._ask_station_name() is None and window.ask_save_name() is None


def test_train_panel(window, monkeypatch):
    panel, ctl = window.trains, window.ctl
    assert isinstance(panel, TrainPanel) and panel.list.count() == 5
    panel.list.setCurrentRow(2)
    original = list(ctl.trains[103].stops)
    assert panel.route() == original and "Port Said" in original
    panel.save()
    assert ctl.trains[103].stops == original, "Saving an unchanged train changes nothing"

    panel.add_stop("Beni Suef")
    press(window.map, at(window.map, "Minya"))
    panel.add_stop("Minya")  # The same station twice in a row is ignored
    assert panel.route() == original + ["Beni Suef", "Minya"]
    panel.remove_stop()
    panel.save()
    assert ctl.trains[103].stops == original + ["Beni Suef"]

    panel.btn_new.click()
    assert panel.train_id == 106 and panel.route() == [] and not panel.btn_delete.isVisible()
    panel.add_stop("Cairo")
    panel.add_stop("Suez")
    panel.set_color(ctl.cfg.get_preset_train_colors()[1])
    monkeypatch.setattr(QColorDialog, "getColor", lambda *a: QColor(9, 8, 7))
    panel.pick_color()
    panel.delay.setValue(4)
    panel.btn_save.click()
    assert (ctl.trains[106].color, ctl.trains[106].start_delay) == ((9, 8, 7), 240)
    panel.btn_delete.click()
    assert 106 not in ctl.trains
    ctl.select_train(101)
    assert panel.list.currentRow() == 0
    panel.clear_all()
    assert not ctl.trains and panel.list.count() == 0
    assert not dot_icon((1, 2, 3)).isNull()
    calls = []
    button("Go", lambda: calls.append(1)).click()
    assert calls == [1]


def test_confirm_dialogs(qapp, cfg, maps, monkeypatch):
    win = MainWindow(cfg, str(maps))
    win.timer.stop()
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.No)
    assert not win.confirm("?") and not win.trains.confirm("?")
    win.trains.clear_all()
    assert win.ctl.trains, "Declining keeps the trains"
    win.ctl.add_station("Unsaved", 0, 0)
    win.open_map("HUB")
    win.random_map()
    assert win.ctl.scenario_name == "EGYPT" and win.map_pick.currentText() == "EGYPT"
    event = QCloseEvent()
    win.closeEvent(event)
    assert not event.isAccepted()
    win.ask_save_name = lambda: "hub"
    saved = (maps / "hub.json").read_text()
    win.save_map()
    assert (maps / "hub.json").read_text() == saved, "Declining does not overwrite"


def test_window_run_controls(window, qapp):
    ctl = window.ctl
    window.btn_play.click()
    assert ctl.state == "running" and window.tabs.currentWidget() is window.live
    assert not window.tool_buttons["link"].isEnabled() and not window.scheduler.isEnabled()
    window.set_tool("delete")
    assert window.map.tool == "select"
    for _ in range(12):
        window.tick()
    assert window.frames == 12 and window.clock.text() == "Day 1  00:12"
    assert window.live.table.topLevelItemCount() == 5
    assert isinstance(window.live, LivePanel) and "trips booked" in window.live.summary.text()
    window.live.table.setCurrentItem(window.live.table.topLevelItem(1))
    assert ctl.selected_train == 102
    window.map.grab()
    moving = next(t for t, a in ctl.train_agents.items() if a.on_network)
    spot = window.map.to_screen(*ctl.train_agents[moving].visual_pos)
    assert window.map.train_at(spot) is not None
    press(window.map, spot)
    ctl.engine.unroutable_trains.add(101)
    window.live.refresh()
    assert window.live.table.topLevelItem(0).text(1) == "No route"

    window.btn_play.click()
    assert "Resume" in window.btn_play.text()
    window.tick()
    assert window.frames == 12
    window.btn_stop.click()
    assert ctl.editing and "Play" in window.btn_play.text() and window.live.table.topLevelItemCount() == 0
    window.speed.setValue(30)
    assert ctl.engine.sim_speed == 3.0 and window.speed_label.text() == "3×"
    window.scheduler.activated.emit(1)
    assert ctl.engine.algorithm_name == "GREEDY"
    window.btn_timeline.click()
    assert not window.timeline.isVisible()


def test_window_map_controls(window, maps):
    window.open_map("HUB")
    assert window.ctl.scenario_name == "HUB"
    window.ask_save_name = lambda: "mine"
    window.btn_save.click()
    assert (maps / "mine.json").exists() and window.map_pick.currentText() == "MINE"
    window.btn_random.click()
    assert window.map_pick.currentText() == "RANDOM"


def test_timeline(window):
    timeline, ctl = window.timeline, window.ctl
    assert isinstance(timeline, Timeline) and isinstance(timeline.canvas, TimelineCanvas)
    canvas = timeline.canvas
    assert clock_text(90061) == "01:01"
    night = ScheduleEvent(1, "Luxor", "Aswan", 86000, 87000, (9, 9, 200))
    assert day_pieces(night) == [(86000, 86400), (0, 600)]
    ctl.planned_events.append(night)
    canvas.rebuild()
    image = canvas.grab().toImage()
    bar, event = canvas.bars[0]
    assert event is night and image.pixelColor(bar.center().toPoint()) == QColor(9, 9, 200)
    text = canvas.describe(bar.center().x(), bar.center().y())
    assert "Train 1" in text and canvas.describe(0, 0) == ""
    for point in (bar.center().toPoint(), QPoint(1, 1)):
        assert canvas.event(QHelpEvent(QEvent.ToolTip, point, canvas.mapToGlobal(point)))
    assert canvas.x_of(0) < canvas.x_of(3600)


def test_main(monkeypatch, qapp):
    monkeypatch.setattr(main.QApplication, "exec", lambda self: 0)
    assert main.main() == 0
