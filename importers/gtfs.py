"""
GTFS Timetable Importer.

Reads stops.txt, stop_times.txt and trips.txt from a GTFS folder or zip file. Each
rail trip becomes a train with booked times. GTFS has no track layout, so sections
are inferred between stops with straight-line lengths: replace them with real
infrastructure (OpenStreetMap or railML) before trusting run times.
"""

import csv
import io
import zipfile
from pathlib import Path
from typing import Dict, List, Optional
import networkx as nx
from importers.common import drawing_positions, haversine_km, unique_name

BOARDING_SECONDS = 120


def read_table(source: str, name: str) -> List[dict]:
    """Reads one GTFS text file from a folder or zip."""
    path = Path(source)
    if path.is_dir():
        text = (path / name).read_text(encoding="utf-8-sig")
    else:
        with zipfile.ZipFile(path) as archive:
            text = archive.read(name).decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


def parse_time(text: str) -> int:
    """Seconds after midnight from HH:MM:SS; hours may exceed 23."""
    hours, minutes, seconds = (int(part) for part in text.strip().split(":"))
    return hours * 3600 + minutes * 60 + seconds


def _sections(pairs: Dict[frozenset, float], detour: float = 1.2) -> List[tuple]:
    """Drops links that only skip stops: ones another route covers about as directly."""
    graph = nx.Graph()
    for pair, km in pairs.items():
        graph.add_edge(*sorted(pair), km=km)
    for u, v, km in sorted(graph.edges(data="km"), key=lambda e: -e[2]):
        graph.remove_edge(u, v)
        if not (nx.has_path(graph, u, v) and nx.shortest_path_length(graph, u, v, "km") <= detour * km):
            graph.add_edge(u, v, km=km)
    return sorted((*sorted((u, v)), km) for u, v, km in graph.edges(data="km"))


def import_gtfs(source: str, service_id: Optional[str] = None, limit: Optional[int] = None) -> dict:
    """
    Converts a GTFS feed to map file data.

    Args:
        source: Folder or zip holding the feed.
        service_id: Only trips of this service (one kind of day).
        limit: Keep at most this many trips, earliest first.
    """
    stops = {row["stop_id"]: row for row in read_table(source, "stops.txt")}
    trips = {
        row["trip_id"] for row in read_table(source, "trips.txt")
        if service_id is None or row["service_id"] == service_id
    }
    visits: Dict[str, list] = {}
    for row in read_table(source, "stop_times.txt"):
        if row["trip_id"] in trips and row.get("arrival_time") and row.get("departure_time"):
            visits.setdefault(row["trip_id"], []).append((
                int(row["stop_sequence"]), row["stop_id"],
                parse_time(row["arrival_time"]), parse_time(row["departure_time"])
            ))

    names: Dict[str, str] = {}
    coordinates: Dict[str, tuple] = {}
    taken: set = set()

    def station(stop_id: str) -> str:
        key = stops[stop_id].get("parent_station") or stop_id
        if key not in names:
            names[key] = unique_name(stops[key]["stop_name"].replace(",", " "), taken)
            coordinates[names[key]] = (float(stops[key]["stop_lat"]), float(stops[key]["stop_lon"]))
        return names[key]

    journeys = []
    for trip_id, rows in visits.items():
        calls = []
        for _, stop_id, arrive, depart in sorted(rows):
            name = station(stop_id)
            if not calls or calls[-1][0] != name:
                calls.append((name, arrive, depart))
        if len(calls) >= 2:
            journeys.append((calls[0][2], trip_id, calls))
    journeys.sort()
    journeys = journeys[:limit]

    pairs: Dict[frozenset, float] = {}
    for _, _, calls in journeys:
        for (a, _, _), (b, _, _) in zip(calls, calls[1:]):
            pairs[frozenset((a, b))] = max(0.1, haversine_km(coordinates[a], coordinates[b]))

    trains = []
    for number, (departure, trip_id, calls) in enumerate(journeys, 1):
        entries = []
        for index, (_, arrive, depart) in enumerate(calls):
            entry = {"stop_index": index}
            if index:
                entry["arrive_min"] = arrive / 60
            if index + 1 < len(calls):
                entry["depart_min"] = depart / 60
                if index:
                    entry["dwell_min"] = max(0, depart - arrive) / 60
            entries.append(entry)
        trains.append({
            "id": number, "trip_id": trip_id, "stops": [c[0] for c in calls],
            "color": [(number * 55 + 60) % 256, (number * 85 + 90) % 256, (number * 125 + 120) % 256],
            "start_delay_min": max(0, departure - BOARDING_SECONDS) / 60,
            "priority": 2, "repeat": "once", "calls": entries,
        })

    used = {name for pair in pairs for name in pair}
    drawn = drawing_positions({n: c for n, c in coordinates.items() if n in used})
    return {
        "name": "GTFS import",
        "description": "Imported from a GTFS feed. Track layout and lengths are inferred.",
        "stations": [{"name": n, "x": x, "y": y} for n, (x, y) in sorted(drawn.items())],
        "tracks": [{"from": a, "to": b, "length_km": round(km, 3)} for a, b, km in _sections(pairs)],
        "trains": trains,
    }
