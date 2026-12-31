"""Clicking things selects them visibly."""

import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest

import main
from ui import MainWindow


@pytest.fixture
def window(cfg, tmp_path):
    app = main.create_app()
    for source in Path("data/maps").glob("*.json"):
        shutil.copy(source, tmp_path)
    win = MainWindow(cfg, str(tmp_path))
    win.timer.stop()
    win.show()
    app.processEvents()
    yield win
    win.ctl.unsaved = False
    win.close()


def click(view, point):
    QTest.mouseClick(view, Qt.LeftButton, pos=point.toPoint())


def test_stations_and_tracks_are_selected(window):
    view, ctl = window.map, window.ctl
    at = lambda name: view.to_screen(*ctl.graph.get_pos(name))
    before = view.grab().toImage()
    click(view, at("Cairo"))
    assert view.picked == "Cairo" and view.grab().toImage() != before
    assert "Cairo" in view.describe_picked() and "Delete" in view.describe_picked()
    click(view, (at("Aswan") + at("Luxor")) / 2)
    assert set(view.picked) == {"Aswan", "Luxor"} and "km" in view.describe_picked()
    QTest.keyClick(view, Qt.Key_A)
    QTest.keyClick(view, Qt.Key_Delete)
    assert view.picked is None and not ctl.graph.graph.has_edge("Aswan", "Luxor")
    click(view, at("Suez"))
    QTest.keyClick(view, Qt.Key_Backspace)
    assert not ctl.graph.has_station("Suez") and view.picked is None
    click(view, at("Cairo"))
    click(view, QPointF(20, 200))
    assert view.picked is None
    click(view, at("Cairo"))
    ctl.load_map("HUB")
    assert view.picked is None


def test_train_selection_shows_its_route(window):
    view, ctl = window.map, window.ctl
    plain = view.grab().toImage()
    window.trains.list.setCurrentRow(2)
    assert ("Ismailia", "Cairo") in view.route_edges() and view.grab().toImage() != plain
    click(view, QPointF(20, 200))
    assert ctl.selected_train is None and window.trains.list.currentRow() == -1
    assert view.route_edges() == []


def test_clicking_the_timeline_selects_a_train(window):
    window.ctl.play_pause()
    canvas = window.timeline.canvas
    canvas.grab()
    bar, booking = canvas.bars[0]
    QTest.mouseClick(canvas, Qt.LeftButton, pos=bar.center().toPoint())
    assert window.ctl.selected_train == booking.train_id
    QTest.mouseClick(canvas, Qt.LeftButton, pos=QPoint(1, 1))
    assert window.ctl.selected_train == booking.train_id


@pytest.mark.parametrize("name", ["CAIRO_ALEXANDRIA", "LONDON", "EMPTY"])
def test_every_map_draws_without_errors(window, monkeypatch, name):
    errors = []
    monkeypatch.setattr("sys.excepthook", lambda *info: errors.append(info[1]))
    window.ctl.load_map(name)
    window.map.picked = next(iter(window.ctl.graph.get_all_edges()), None)
    window.map.grab()
    window.ctl.play_pause()
    for _ in range(30):
        window.tick()
    window.map.grab()
    assert not errors
