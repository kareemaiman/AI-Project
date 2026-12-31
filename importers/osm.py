"""
OpenStreetMap Importer.

Reads an Overpass API JSON extract holding railway ways and station nodes, for
example the saved result of:

    [out:json];
    (way["railway"="rail"](area); node["railway"~"station|halt"](area););
    (._;>;);
    out body;

Lengths follow the mapped geometry. Speed limits and track counts are only as good
as the OpenStreetMap tags; check them before relying on timings.
"""

import heapq
import json
import math
from typing import Dict, List, Optional
from importers.common import drawing_positions, haversine_km, unique_name

URBAN = {"subway", "light_rail", "monorail", "tram"}  # Stations of other railways


def parse_tracks(text) -> int:
    """Reads a tracks tag, taking anything unreadable as a single line."""
    try:
        return max(1, int(str(text).split(";")[0]))
    except ValueError:
        return 1


def parse_speed(text: Optional[str]) -> Optional[float]:
    """Reads a maxspeed tag in km/h or mph."""
    if not text:
        return None
    parts = text.split(";")[0].split()
    try:
        value = float(parts[0])
    except (ValueError, IndexError):
        return None
    return value * 1.609344 if len(parts) > 1 and parts[1] == "mph" else value


def _station_name(tags: dict) -> Optional[str]:
    """A Latin-script name if there is one, the local name if not, else None."""
    names = [tags[k] for k in ("name:en", "int_name", "name") if tags.get(k)]
    latin = [n for n in names if any(c.isascii() and c.isalpha() for c in n)]
    return (latin or names or [None])[0]


def _arabic_names(data: dict) -> Dict[str, str]:
    """Arabic names of stations, keyed by the name the map uses."""
    found = {}
    for element in data.get("elements", []):
        tags = element.get("tags", {})
        shown = _station_name(tags)
        for key in ("name:ar", "name"):
            value = tags.get(key, "")
            if shown and any("\u0600" <= c <= "\u06ff" for c in value):
                found.setdefault(shown.strip(), value)
                break
    return found


def _read(data: dict, include_urban: bool = False):
    """Splits an extract into node positions, rail adjacency and station nodes."""
    positions, stations, ways = {}, {}, []
    lines = {"rail"} | (URBAN | {"narrow_gauge"} if include_urban else set())
    stops = {"station", "halt"} | ({"tram_stop"} if include_urban else set())
    for element in data.get("elements", []):
        tags = element.get("tags", {})
        if element["type"] == "node":
            positions[element["id"]] = (element["lat"], element["lon"])
            urban = not include_urban and (tags.get("station") in URBAN or tags.get("subway") == "yes")
            name = _station_name(tags)
            if tags.get("railway") in stops and name is not None and not urban:
                stations[element["id"]] = name
        elif element["type"] == "way" and tags.get("railway") in lines and "service" not in tags:
            ways.append((element["nodes"], tags))

    adjacency: Dict[int, Dict[int, tuple]] = {}
    for nodes, tags in ways:
        info = (parse_speed(tags.get("maxspeed")), parse_tracks(tags.get("tracks", 1)))
        for a, b in zip(nodes, nodes[1:]):
            if a in positions and b in positions:
                length = haversine_km(positions[a], positions[b])
                adjacency.setdefault(a, {})[b] = (length, *info)
                adjacency.setdefault(b, {})[a] = (length, *info)
    return positions, adjacency, stations


def _merge(positions, adjacency, seeds: list, radius_km: float):
    """
    Collapses the track within a radius of each seed node into that seed.

    OpenStreetMap draws every track separately, so without this a station or
    junction touches only one of them and double lines look single.
    """
    cell = max(radius_km, 0.001) / 100.0  # Degrees; a degree is at least 100 km here
    buckets: Dict[tuple, list] = {}
    for node in adjacency:
        lat, lon = positions[node]
        buckets.setdefault((int(lat // cell), int(lon // cell)), []).append(node)

    owner: Dict[int, int] = {}
    for seed in seeds:
        if seed in owner:
            continue
        row, col = (int(v // cell) for v in positions[seed])
        for r in range(row - 1, row + 2):
            for c in range(col - 2, col + 3):
                for node in buckets.get((r, c), ()):
                    if node not in owner and haversine_km(positions[seed], positions[node]) <= radius_km:
                        owner[node] = seed
        owner[seed] = seed

    merged: Dict[int, Dict[int, tuple]] = {}
    for a, links in adjacency.items():
        for b, (length, speed, tracks) in links.items():
            u, v = owner.get(a, a), owner.get(b, b)
            if u != v:
                length_uv = length + haversine_km(positions[u], positions[a]) \
                    + haversine_km(positions[b], positions[v])
                merged.setdefault(u, {})[v] = (length_uv, speed, tracks)
    return merged, owner


def _snap(positions, adjacency, stations, within_km: float) -> Dict[int, str]:
    """Attaches each station to the nearest point on the track."""
    taken: set = set()
    placed: Dict[int, str] = {}
    for node, name in sorted(stations.items()):
        if node in adjacency:
            best = node
        else:
            best = min(adjacency, key=lambda n: haversine_km(positions[n], positions[node]), default=None)
            if best is None or haversine_km(positions[best], positions[node]) > within_km:
                continue
        if best not in placed:
            placed[best] = unique_name(name, taken)
    return placed


def _tidy(sections: Dict[frozenset, list], junctions: set) -> None:
    """Removes junctions that lead nowhere and joins sections through plain ones."""
    links: Dict[str, set] = {}
    for a, b in map(sorted, sections):
        links.setdefault(a, set()).add(b)
        links.setdefault(b, set()).add(a)
    queue = sorted(junctions)
    while queue:
        node = queue.pop()
        near = sorted(links.get(node, ()))
        if node not in junctions or len(near) > 2:
            continue
        old = [sections.pop(frozenset((node, other))) for other in near]
        for other in near:
            links[other].discard(node)
        links.pop(node, None)
        junctions.discard(node)
        if len(near) == 2:
            a, b = near
            first, second = (min(routes, key=lambda r: r[0]) for routes in old)
            count = min(_track_count(old[0]), _track_count(old[1]))
            joined = (first[0] + second[0], first[1] + second[1], count)
            sections.setdefault(frozenset((a, b)), []).append(joined)
            links[a].add(b)
            links[b].add(a)
        queue.extend(n for n in near if n in junctions)


def _track_count(routes: list) -> int:
    """Running lines between two points: mapped side by side, or tagged."""
    shortest = min(r[0] for r in routes)
    beside = sum(r[0] <= shortest * 1.1 + 0.2 for r in routes)
    return max(beside, max(r[2] for r in routes))


def _chain(start: int, step: int, adjacency, keys: set):
    """Follows plain track from one key point to the next."""
    path, length, speeds, tracks = [start, step], 0.0, [], []
    previous, node = start, step
    while True:
        km, speed, count = adjacency[previous][node]
        length += km
        speeds += [speed] if speed else []
        tracks.append(count)
        if node in keys:
            return node, length, speeds, min(tracks), path
        onward = [n for n in adjacency[node] if n != previous]
        previous, node = node, onward[0]
        path.append(node)


def _renamed(pair: frozenset, local: Dict[str, str]):
    """The pair with each replaced local name swapped for its placeholder."""
    placeholder = {original: new for new, original in local.items()}
    return [placeholder.get(name, name) for name in pair]


def import_osm(
    path: str, snap_within_km: float = 0.5, merge_km: float = 0.3, include_urban: bool = False
) -> dict:
    """
    Converts an Overpass JSON file to map file data.

    Track within merge_km of a station or a set of points is treated as one place.
    Places where three or more lines meet become junctions. Routes of similar length
    between the same two places become parallel tracks.
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    arabic = _arabic_names(data)
    positions, adjacency, stations = _read(data, include_urban)
    names = _snap(positions, adjacency, stations, snap_within_km)
    seeds = sorted(names) + sorted(n for n, links in adjacency.items() if len(links) >= 3)
    adjacency, owner = _merge(positions, adjacency, seeds, merge_km)
    renamed: Dict[int, str] = {}
    for node, name in sorted(names.items()):
        renamed.setdefault(owner.get(node, node), name)  # Nearby stations become one
    names = {node: name for node, name in renamed.items() if node in adjacency}

    keys = set(names) | {n for n, links in adjacency.items() if len(links) != 2}
    junctions: set = set()
    for node in sorted(keys - set(names)):
        if len(adjacency[node]) >= 2:
            names[node] = f"Junction {len(junctions) + 1}"
            junctions.add(names[node])

    # Unnamed line ends are not places a train can use, so their stubs are dropped
    sections: Dict[frozenset, list] = {}
    walked: set = set()
    for start in sorted(names):
        for step in sorted(adjacency[start]):
            if (start, step) in walked:
                continue
            end, length, speeds, tracks, route = _chain(start, step, adjacency, keys)
            walked.update({(start, step), (end, route[-2])})
            if end in names and end != start:
                sections.setdefault(frozenset((names[start], names[end])), []).append(
                    (length, speeds, tracks)
                )
    _tidy(sections, junctions)

    local: Dict[str, str] = {}
    for node, name in sorted(names.items()):
        if not any(c.isascii() and c.isalpha() for c in name):
            names[node] = f"Station {len(local) + 1}"
            local[names[node]] = name
    sections = {frozenset(_renamed(pair, local)): routes for pair, routes in sections.items()}

    used = {name for pair in sections for name in pair}
    local = {**{n: arabic[n] for n in used if n in arabic}, **local}
    coordinates = {name: positions[node] for node, name in names.items() if name in used}
    drawn = drawing_positions(coordinates)
    tracks = []
    for pair, routes in sorted(sections.items(), key=lambda kv: sorted(kv[0])):
        a, b = sorted(pair)
        speeds = [s for _, found, _ in routes for s in found]
        entry = {"from": a, "to": b, "length_km": round(min(r[0] for r in routes), 3) or 0.001}
        count = _track_count(routes)
        if speeds:
            entry["speed_kmh"] = round(min(speeds), 1)
        if count > 1:
            entry["tracks"] = count
        tracks.append(entry)

    return {
        "name": "OpenStreetMap import",
        "description": "Imported from OpenStreetMap data, (c) OpenStreetMap contributors (ODbL).",
        "stations": [
            {"name": n, "x": x, "y": y, **({"junction": True} if n in junctions else {}),
             **({"local_name": local[n]} if n in local else {})}
            for n, (x, y) in sorted(drawn.items())
        ],
        "tracks": tracks,
        "trains": [],
    }
