"""Tests for the importers, using small hand-made files."""

import json
import zipfile

import pytest

from core.scenario_format import graph_from_dict, trains_from_dict
from importers import import_gtfs, import_osm, import_railml
from importers.common import drawing_positions, haversine_km, unique_name
from importers.gtfs import _sections, parse_time, read_table
from importers.osm import (_merge, _renamed, _station_name, _tidy, _track_count,
                           parse_speed)
from importers.railml import _end, _find_all, _local


def test_geometry_helpers():
    assert haversine_km((0, 0), (0, 1)) == pytest.approx(111.19, abs=0.1)
    drawn = drawing_positions({"north": (1, 0), "south": (0, 1)})
    assert drawn["north"][1] < drawn["south"][1] and drawn["north"][0] < drawn["south"][0]
    assert drawing_positions({}) == {} and drawing_positions({"a": (1, 1)}) == {"a": (60, 60)}
    taken = set()
    assert [unique_name("X", taken), unique_name("X", taken), unique_name(" ", taken)] == ["X", "X 2", "Unnamed"]


def osm_file(tmp_path):
    """A Y-shaped line: two stations join at a junction, one leg double-tagged."""
    def node(i, lat, lon, **tags):
        return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": tags}

    elements = [
        node(1, 30.0, 31.0, railway="station", name="West"), node(2, 30.0, 31.1),
        node(3, 30.0, 31.2), node(4, 30.1, 31.3, railway="station", name="North"),
        node(5, 29.9, 31.3, railway="halt", **{"name:en": "South"}),
        node(6, 40.0, 40.0, railway="station", name="Far away"),
        {"type": "way", "id": 10, "nodes": [1, 2, 3], "tags": {"railway": "rail", "maxspeed": "120", "tracks": "2"}},
        {"type": "way", "id": 11, "nodes": [3, 4], "tags": {"railway": "rail", "maxspeed": "60 mph"}},
        {"type": "way", "id": 12, "nodes": [3, 5], "tags": {"railway": "rail"}},
        {"type": "way", "id": 13, "nodes": [2, 6], "tags": {"railway": "rail", "service": "yard"}},
    ]
    path = tmp_path / "x.json"
    path.write_text(json.dumps({"elements": elements}))
    return path


def test_osm(tmp_path):
    data = import_osm(str(osm_file(tmp_path)))
    names = {s["name"] for s in data["stations"]}
    assert names == {"West", "North", "South", "Junction 1"}
    main = next(t for t in data["tracks"] if "West" in (t["from"], t["to"]))
    assert main["tracks"] == 2 and main["speed_kmh"] == 120 and main["length_km"] == pytest.approx(19.3, abs=0.2)
    assert graph_from_dict(data).junctions == {"Junction 1"}
    assert parse_speed(None) is None and parse_speed("signals") is None
    assert parse_speed("60 mph") == pytest.approx(96.56, abs=0.01)


def gtfs_folder(tmp_path):
    files = {
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon,parent_station\n"
                     "a,Alpha,30.0,31.0,\nb,Beta,30.0,31.5,\nc,Gamma,30.0,32.0,\nc1,Gamma P1,30.0,32.0,c\n",
        "trips.txt": "trip_id,service_id\nslow,WK\nfast,WK\nsunday,SU\n",
        "stop_times.txt": "trip_id,stop_sequence,stop_id,arrival_time,departure_time\n"
                          "slow,1,a,06:00:00,06:00:00\nslow,2,b,06:30:00,06:35:00\nslow,3,c1,07:05:00,07:05:00\n"
                          "fast,1,a,08:00:00,08:00:00\nfast,2,c,08:50:00,08:50:00\n"
                          "sunday,1,a,09:00:00,09:00:00\nsunday,2,b,09:30:00,09:30:00\n",
    }
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    return tmp_path, files


def test_gtfs(tmp_path):
    folder, files = gtfs_folder(tmp_path)
    data = import_gtfs(str(folder), service_id="WK")
    graph = graph_from_dict(data)
    trains = trains_from_dict(data, graph)
    assert len(graph.get_all_edges()) == 2  # The express link only skips a stop
    assert [t.stops for t in trains.values()] == [["Alpha", "Beta", "Gamma"], ["Alpha", "Gamma"]]
    assert trains[1].calls[1] == {"arrive": 23400, "depart": 23700, "dwell": 300}
    assert trains[1].runs_once and trains[1].start_delay == 21600 - 120
    assert len(import_gtfs(str(folder), limit=1)["trains"]) == 1

    archive = tmp_path / "feed.zip"
    with zipfile.ZipFile(archive, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    assert read_table(str(archive), "trips.txt")[0]["trip_id"] == "slow"
    assert parse_time("25:00:01") == 90001
    assert _sections({frozenset("ab"): 1.0}) == [("a", "b", 1.0)]


def test_railml(tmp_path):
    xml = """<railml xmlns="https://www.railml.org/schemas/2013"><infrastructure>
    <operationControlPoints>
      <ocp id="o1" name="One"><geoCoord coord="30.0 31.0"/></ocp>
      <ocp id="o2" name="Two"><geoCoord coord="30.5 31.0"/></ocp>
      <ocp id="o3" name="Three"/>
    </operationControlPoints>
    <tracks>
      <track id="t1"><trackTopology>
        <trackBegin pos="0"><macroscopicNode ocpRef="o1"/></trackBegin>
        <trackEnd pos="55000"><macroscopicNode ocpRef="o2"/></trackEnd></trackTopology>
        <trackElements><speedChanges><speedChange vMax="140"/></speedChanges></trackElements></track>
      <track id="t2"><trackTopology>
        <trackBegin pos="0"><macroscopicNode ocpRef="o2"/></trackBegin>
        <trackEnd pos="55000"><macroscopicNode ocpRef="o1"/></trackEnd></trackTopology></track>
      <track id="t3"><trackTopology><trackBegin pos="0"/><trackEnd pos="1"/></trackTopology></track>
    </tracks></infrastructure></railml>"""
    path = tmp_path / "n.xml"
    path.write_text(xml)
    data = import_railml(str(path))
    assert data["tracks"] == [{"from": "One", "to": "Two", "length_km": 55.0, "speed_kmh": 140.0, "tracks": 2}]
    assert len(data["stations"]) == 3

    import xml.etree.ElementTree as ET
    root = ET.fromstring(xml)
    assert _local(root) == "railml" and len(_find_all(root, "ocp")) == 3
    assert _end(_find_all(root, "track")[0], "trackBegin") == ("o1", 0.0)
    assert _end(_find_all(root, "track")[2], "trackBegin") is None


def test_osm_merges_parallel_tracks_and_skips_metro(tmp_path):
    """Two unconnected ways pass each station, about 20 m apart, as real double lines do."""
    def node(i, lat, lon, **tags):
        return {"type": "node", "id": i, "lat": lat, "lon": lon, "tags": tags}

    elements = [node(1, 30.0, 31.0, railway="station", name="West"),
                node(2, 30.0, 31.1, railway="station", name="East"),
                node(3, 30.0, 31.05, railway="station", station="subway", name="Metro"),
                node(10, 30.0001, 30.999), node(11, 30.0001, 31.05), node(12, 30.0001, 31.101),
                node(20, 29.9999, 30.999), node(21, 29.9999, 31.05), node(22, 29.9999, 31.101)]
    elements += [{"type": "way", "id": i, "nodes": nodes, "tags": {"railway": "rail"}}
                 for i, nodes in ((100, [10, 11, 12]), (101, [20, 21, 22]))]
    path = tmp_path / "double.json"
    path.write_text(json.dumps({"elements": elements}))
    data = import_osm(str(path))
    assert [s["name"] for s in data["stations"]] == ["East", "West"]
    assert len(data["tracks"]) == 1 and data["tracks"][0]["tracks"] == 2
    assert data["tracks"][0]["length_km"] == pytest.approx(9.8, abs=0.3)


def test_osm_tidy_and_track_count():
    sections = {frozenset("AJ"): [(1.0, [], 2)], frozenset("JB"): [(2.0, [90.0], 1)],
                frozenset("BK"): [(1.0, [], 1)]}
    junctions = {"J", "K"}
    _tidy(sections, junctions)
    assert sections == {frozenset("AB"): [(3.0, [90.0], 1)]} and not junctions
    assert _track_count([(10.0, [], 1), (10.5, [], 1), (30.0, [], 1)]) == 2
    positions = {1: (30.0, 31.0), 2: (30.0, 31.0001), 3: (30.0, 31.1)}
    links = {1: {2: (0.01, None, 1)}, 2: {1: (0.01, None, 1), 3: (9.6, None, 1)}, 3: {2: (9.6, None, 1)}}
    merged, owner = _merge(positions, links, [1], 0.3)
    assert set(merged) == {1, 3} and owner[2] == 1


def test_osm_station_names(tmp_path):
    assert _station_name({"name": "طنطا", "name:en": "Tanta"}) == "Tanta"
    assert _station_name({"name": "طنطا"}) == "طنطا" and _station_name({}) is None
    assert _renamed(frozenset(["طنطا"]), {"Station 1": "طنطا"}) == ["Station 1"]

    def node(i, lon, **tags):
        return {"type": "node", "id": i, "lat": 30.0, "lon": lon, "tags": {"railway": "station", **tags}}

    elements = [node(1, 31.0, name="West"), node(2, 31.05), node(3, 31.1, name="طنطا"),
                {"type": "way", "id": 9, "nodes": [1, 2, 3], "tags": {"railway": "rail"}}]
    path = tmp_path / "names.json"
    path.write_text(json.dumps({"elements": elements}), encoding="utf-8")
    stations = import_osm(str(path))["stations"]
    assert [(s["name"], s.get("local_name")) for s in stations] == [("Station 1", "طنطا"), ("West", None)]
