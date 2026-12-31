"""Tests for undo and the online import. Nothing here touches the network."""

import io
import json
import shutil
import threading
import urllib.error
from pathlib import Path

import pytest

import main
from core.scenario_format import graph_from_dict
from importers import online
from importers.osm import import_osm, parse_tracks
from tools import import_city
from ui import Controller, MainWindow, import_dialog
from ui.import_dialog import ImportDialog


def node(i, lat, lon, **tags):
    return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": tags}


def extract(kind="rail", stop="station"):
    return json.dumps({"elements": [
        node(1, 30.0, 31.0, railway=stop, name="West"), node(2, 30.0, 31.1, railway=stop, name="East"),
        {"type": "way", "id": 9, "nodes": [1, 2], "tags": {"railway": kind, "tracks": "two"}},
    ]}).encode()


FOUND = json.dumps([{"display_name": "Test Town, Egypt", "osm_type": "relation", "osm_id": 5,
                     "boundingbox": ["29", "31", "30", "32"]}]).encode()


def server(answer=extract()):
    """Stands in for urlopen: the search finds one place, the download returns answer."""
    def open_url(request, timeout):
        assert request.get_header("User-agent").startswith("SmartRail")
        return io.BytesIO(answer if request.data else FOUND)
    return open_url


@pytest.fixture
def settings(cfg, tmp_path):
    cfg.data["import"] = {**cfg.data["import"], "cache_dir": str(tmp_path / "raw")}
    return cfg


@pytest.fixture
def maps(tmp_path):
    folder = tmp_path / "maps"
    folder.mkdir()
    shutil.copy("data/maps/egypt.json", folder)
    return folder


def test_search_and_import(settings, maps):
    place = online.search_places(settings, " town ", server())[0]
    assert place.short_name == "Test Town" and place.bbox == (29.0, 30.0, 31.0, 32.0)
    assert online.search_places(settings, "  ", server()) == []
    path, data = online.import_place(settings, place, maps, opener=server())
    assert path.name == "test_town.json" and data["name"] == "Test Town"
    assert [s["name"] for s in data["stations"]] == ["East", "West"]
    assert graph_from_dict(json.loads(path.read_text())).graph.number_of_edges() == 1
    again, _ = online.import_place(settings, place, maps, opener=server())
    assert again.name == "test_town_2.json", "An existing map is never replaced"


def test_query_and_names():
    place = online.Place("X", "relation", 5, (1, 2, 3, 4))
    assert "area(id:3600000005)" in online.overpass_query(place, False, 60)
    assert "subway" not in online.overpass_query(place, False, 60)
    place.osm_type = "way"
    assert "area(id:2400000005)" in online.overpass_query(place, True, 60)
    place.osm_type = "node"
    query = online.overpass_query(place, True, 60)
    assert "(1,2,3,4)" in query and "subway" in query and "tram_stop" in query
    assert online.file_stem(" New  York / NY ") == "new_york_ny" and online.file_stem("...") == "imported"


def test_urban_lines_are_optional(tmp_path):
    path = tmp_path / "metro.json"
    path.write_bytes(extract("tram", "tram_stop"))
    assert import_osm(str(path))["tracks"] == []
    assert len(import_osm(str(path), include_urban=True)["tracks"]) == 1
    assert [parse_tracks(t) for t in ("2", "2;1", "two", 0)] == [2, 2, 1, 1]


def test_import_failures(settings, maps):
    def down(request, timeout):
        raise urllib.error.URLError("no network")

    with pytest.raises(online.ImportFailed, match="Could not reach"):
        online.search_places(settings, "x", down)
    place = online.Place("X", "relation", 5, (1, 2, 3, 4))
    for answer, message in ((b'{"elements": []}', "No connected railway"),
                            (b'{"elements": [], "remark": "timed out"}', "timed out"),
                            (b"<html>busy</html>", "could not be read")):
        with pytest.raises(online.ImportFailed, match=message):
            online.import_place(settings, place, maps, opener=server(answer))
    settings.data["import"]["max_download_mb"] = 0
    with pytest.raises(online.ImportFailed, match="too large"):
        online.fetch(settings, "https://example.test", opener=server())
    assert [p.name for p in maps.iterdir()] == ["egypt.json"]


def test_command_line(monkeypatch, settings, maps, capsys):
    monkeypatch.setattr(import_city, "ConfigManager", lambda: settings)
    place = online.Place("Test Town, Egypt", "relation", 5, (1, 2, 3, 4))
    monkeypatch.setattr(import_city, "search_places", lambda cfg, text: [place])
    monkeypatch.setattr(import_city, "import_place",
                        lambda cfg, p, folder, urban: online.import_place(cfg, p, folder, urban, server()))
    assert import_city.main(["town", "--maps", str(maps)]) == 0
    assert "2 stations" in capsys.readouterr().out
    assert import_city.main(["town", "--pick", "3"]) == 1

    def fail(cfg, text):
        raise online.ImportFailed("offline")

    monkeypatch.setattr(import_city, "search_places", fail)
    assert import_city.main(["town"]) == 1


def test_dialog_and_window(monkeypatch, settings, maps):
    main.create_app()
    place = online.Place("Test Town, Egypt", "relation", 5, (1, 2, 3, 4))
    monkeypatch.setattr(import_dialog, "search_places", lambda cfg, text, language="en": [place])
    monkeypatch.setattr(import_dialog, "import_place",
                        lambda cfg, p, folder, urban: online.import_place(cfg, p, folder, urban, server()))
    window = MainWindow(settings, str(maps))
    window.timer.stop()
    window.confirm = lambda text: True

    def use(dialog):
        dialog.run_in_background = lambda work, done: dialog._finish(done, work())
        assert not dialog.btn_import.isEnabled()
        dialog.start_import()  # Nothing picked yet
        dialog.query.setText("town")
        dialog.search()
        assert dialog.results.count() == 1 and dialog.btn_import.isEnabled()
        dialog.start_import()
        return True

    window.run_dialog = use
    window.btn_import.click()
    assert window.ctl.scenario_name == "TEST_TOWN" and window.map_pick.currentText() == "TEST_TOWN"
    window.ctl.add_station("Unsaved", 0, 0)
    window.confirm = lambda text: False
    window.run_dialog = lambda dialog: pytest.fail("Opened despite unsaved changes")
    window.import_city()


def test_dialog_background_thread(settings, maps):
    app = main.create_app()
    dialog = ImportDialog(settings, maps)
    results = []

    def run(work):
        dialog._start("Working", work, results.append)
        for _ in range(500):
            app.processEvents()
            if not dialog.busy:
                return
            threading.Event().wait(0.01)
        pytest.fail("Background work never finished")

    run(lambda: 7)
    assert results == [7]

    def broken():
        raise KeyError("boom")

    run(broken)
    assert "Import failed" in dialog.status.text() and results == [7]

    def refused():
        raise online.ImportFailed("No luck")

    run(refused)
    assert dialog.status.text() == "No luck"
    dialog._show_places([])
    assert "Nothing" in dialog.status.text()


def test_undo(settings, maps):
    main.create_app()
    ctl = Controller(settings, str(maps))
    ctl.load_map("EGYPT")
    assert not ctl.can_undo
    ctl.undo()
    stations, edges = set(ctl.graph.cached_pos), ctl.graph.graph.number_of_edges()
    trains = dict(ctl.trains)

    ctl.delete_station("Cairo")
    ctl.undo()
    assert set(ctl.graph.cached_pos) == stations and ctl.graph.graph.number_of_edges() == edges
    ctl.add_station("New", 1, 1)
    ctl.add_track("New", "Cairo")
    ctl.undo()
    assert ctl.graph.has_station("New") and not ctl.graph.graph.has_edge("New", "Cairo")
    ctl.undo()
    assert not ctl.graph.has_station("New")
    ctl.delete_track("Aswan", "Luxor")
    ctl.undo()
    assert ctl.graph.graph.has_edge("Aswan", "Luxor")

    ctl.save_train(7, ["Cairo", "Suez"], (1, 2, 3), 0, 2)
    ctl.save_train(7, ["Cairo", "Suez"], (1, 2, 3), 0, 2)  # No change, nothing to undo
    ctl.undo()
    assert ctl.trains == trains and ctl.selected_train is None
    ctl.delete_train(101)
    ctl.clear_trains()
    ctl.undo()
    ctl.undo()
    assert ctl.trains == trains and not ctl.can_undo

    ctl.clear_trains()
    ctl.undo()
    ctl.delete_station("Suez")
    ctl.play_pause()
    assert not ctl.can_undo, "No undo while a simulation is loaded"
    ctl.stop()
    assert ctl.can_undo
    ctl.load_map("EGYPT")
    assert not ctl.can_undo
    for i in range(ctl.UNDO_LIMIT + 5):
        ctl.add_station(f"S{i}", i, i)
    assert len(ctl.history) == ctl.UNDO_LIMIT
