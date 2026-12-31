"""Tests for the Arabic interface."""

import ast
import json
import shutil
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QInputDialog, QLabel, QMessageBox, QWidget

import main
from core.scenario_format import graph_from_dict, scenario_to_dict
from importers.osm import _arabic_names, import_osm
from ui import MainWindow, dialogs, i18n
from ui.arabic import ARABIC
from ui.import_dialog import ImportDialog


@pytest.fixture
def window(cfg, tmp_path):
    main.create_app()
    for source in Path("data/maps").glob("*.json"):
        shutil.copy(source, tmp_path)
    win = MainWindow(cfg, str(tmp_path))
    win.timer.stop()
    win.confirm = win.trains.confirm = lambda text: True
    win.show()
    yield win
    win.ctl.unsaved = False
    win.close()


def test_translation_helpers():
    app = main.create_app()
    assert i18n.tr("Undo") == "Undo" and i18n.arrow() == "→" and i18n.language() == "en"
    assert i18n.saved_language("ar") == "ar", "Nothing saved yet"
    i18n.set_language("ar", remember=True)
    assert i18n.is_arabic() and i18n.arrow() == "←" and i18n.saved_language() == "ar"
    assert app.layoutDirection() == Qt.RightToLeft
    assert i18n.tr("Train {id}", id=7) == "قطار 7" and i18n.tr("Not listed") == "Not listed"
    label = i18n.bind(QLabel(), "setText", "Speed")
    holder = QWidget()
    label.setParent(holder)
    assert label.text() == "السرعة"
    i18n.set_language("en")
    i18n.retranslate(holder)
    assert label.text() == "Speed" and app.layoutDirection() == Qt.LeftToRight


def test_every_shown_string_has_arabic():
    """Literal text passed to tr, bind or button must be in the table."""
    missing = []
    for path in Path("ui").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
                continue
            position = {"tr": 0, "bind": 2, "button": 0}.get(node.func.id)
            if position is None or len(node.args) <= position:
                continue
            text = node.args[position]
            if isinstance(text, ast.Constant) and text.value not in ("", "…", "+", "−"):
                if text.value not in ARABIC:
                    missing.append(f"{path}: {text.value!r}")
    assert not missing


def test_placeholders_match():
    import string
    for english, arabic in ARABIC.items():
        fields = [{f for _, f, _, _ in string.Formatter().parse(t) if f} for t in (english, arabic)]
        assert fields[0] == fields[1], english


def test_window_switches_both_ways(window):
    panel, ctl = window.trains, window.ctl
    panel.list.setCurrentRow(2)
    route = panel.route()
    panel.add_stop("Minya")

    window.btn_language.click()
    assert i18n.saved_language() == "ar" and window.btn_language.text() == "English"
    assert window.btn_undo.text() == "تراجع" and window.tabs.tabText(0) == "القطارات"
    assert panel.route() == route + ["Minya"], "The half-edited form is kept"
    assert panel.stops.item(panel.stops.count() - 1).text() == "المنيا"
    assert "بورسعيد" in panel.list.item(2).text() and panel.title.text() == "قطار 103"
    assert window.live.table.headerItem().text(0) == "القطار"
    assert window.clock.text().startswith("اليوم 1")
    assert "القاهرة" in [a for a in map(ctl.shown, ctl.graph.cached_pos)]
    panel.station_pick.setCurrentIndex(1)
    panel.station_pick.activated.emit(1)
    assert panel.route()[-1] == panel.station_pick.itemData(1), "Stops are stored by their map name"
    panel.save()

    window.btn_play.click()
    for _ in range(3):
        window.tick()
    window.live.refresh()
    assert window.btn_play.text().endswith("إيقاف مؤقت")
    assert window.live.table.topLevelItem(0).text(1) in ARABIC.values()
    canvas = window.timeline.canvas
    assert canvas.x_of(0) > canvas.x_of(3600), "Time runs right to left"
    canvas.grab()
    bar, booking = canvas.bars[0]
    assert "قطار" in canvas.describe(bar.center().x(), bar.center().y())
    assert not window.map.grab().isNull()

    window.btn_stop.click()
    window.btn_language.click()
    assert window.btn_undo.text() == "Undo" and panel.title.text() == "Train 103"
    assert window.live.table.headerItem().text(0) == "Train"


def test_arabic_is_restored_and_messages_translated(window, cfg):
    window.toggle_language()
    messages = []
    window.ctl.message.connect(messages.append)
    window.ctl.add_station("Giza", 1, 1)
    window.ctl.add_track("Giza", "Cairo")
    window.ctl.delete_station("Cairo")
    assert messages == ["تمت إضافة Giza.", "تم ربط Giza والقاهرة.", "تم حذف القاهرة."]
    again = MainWindow(cfg, str(window.ctl.scenario_mgr.maps_dir))
    again.timer.stop()
    assert again.btn_language.text() == "English"


def test_dialogs_use_arabic_buttons(window, monkeypatch):
    window.toggle_language()
    seen = []

    def answer(box):
        seen.append(box.button(QMessageBox.Yes).text())
        return QMessageBox.Yes

    monkeypatch.setattr(QMessageBox, "exec", answer)
    assert dialogs.confirm(window, "?") and seen == ["نعم"]
    monkeypatch.setattr(QInputDialog, "exec",
                        lambda box: seen.append(box.okButtonText()) or QDialog.Accepted)
    assert dialogs.ask_text(window, "Save map", "Map name:", "x") == "x" and seen[-1] == "موافق"
    dialog = ImportDialog(window.cfg, window.ctl.scenario_mgr.maps_dir)
    assert dialog.btn_search.text() == "بحث" and dialog.windowTitle() == ARABIC["Import a railway"]


def test_local_names_survive_saving():
    data = {"stations": [{"name": "Tanta", "local_name": "طنطا", "x": 0, "y": 0}]}
    graph = graph_from_dict(data)
    assert scenario_to_dict("n", "d", graph, {})["stations"][0]["local_name"] == "طنطا"
    graph.remove_station("Tanta")
    assert graph.local_names == {}


def test_import_keeps_arabic_names(tmp_path):
    def node(i, lon, **tags):
        return {"type": "node", "id": i, "lat": 30.0, "lon": lon, "tags": {"railway": "station", **tags}}

    data = {"elements": [
        node(1, 31.0, **{"name": "طنطا", "name:en": "Tanta"}),
        node(2, 31.1, **{"name": "Banha", "name:ar": "بنها"}),
        {"type": "way", "id": 3, "nodes": [1, 2], "tags": {"railway": "rail"}},
    ]}
    assert _arabic_names(data) == {"Tanta": "طنطا", "Banha": "بنها"}
    path = tmp_path / "x.json"
    path.write_text(json.dumps(data))
    assert {s["name"]: s["local_name"] for s in import_osm(str(path))["stations"]} == _arabic_names(data)
