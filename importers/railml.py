"""
railML Infrastructure Importer.

Supports a subset of railML 2.x infrastructure: operation control points (ocp) with
optional geoCoord, and tracks whose ends reference an ocp through macroscopicNode.
Section length comes from the begin and end positions (metres), the speed limit
from the lowest speedChange vMax, and tracks joining the same two points count as
parallel. Signals, switches and rolling stock are not read.
"""

import xml.etree.ElementTree as ET
from typing import Dict, List, Optional
from importers.common import drawing_positions, unique_name


def _local(element: ET.Element) -> str:
    """Tag name without its XML namespace."""
    return element.tag.rsplit("}", 1)[-1]


def _find_all(root: ET.Element, name: str) -> List[ET.Element]:
    """All descendants with a tag name, ignoring namespaces."""
    return [e for e in root.iter() if _local(e) == name]


def _end(track: ET.Element, tag: str) -> Optional[tuple]:
    """(ocp id, position in metres) of a track end, if it references an ocp."""
    for end in _find_all(track, tag):
        for node in _find_all(end, "macroscopicNode"):
            return node.get("ocpRef"), float(end.get("pos", 0))
    return None


def import_railml(path: str) -> dict:
    """Converts a railML 2.x infrastructure file to map file data."""
    root = ET.parse(path).getroot()
    names: Dict[str, str] = {}
    coordinates: Dict[str, tuple] = {}
    taken: set = set()
    for ocp in _find_all(root, "ocp"):
        name = unique_name((ocp.get("name") or ocp.get("id")).replace(",", " "), taken)
        names[ocp.get("id")] = name
        for geo in _find_all(ocp, "geoCoord"):
            lat, lon = geo.get("coord").split()[:2]
            coordinates[name] = (float(lat), float(lon))

    sections: Dict[tuple, list] = {}
    for track in _find_all(root, "track"):
        begin, end = _end(track, "trackBegin"), _end(track, "trackEnd")
        if not begin or not end or begin[0] not in names or end[0] not in names or begin[0] == end[0]:
            continue
        speeds = [float(c.get("vMax")) for c in _find_all(track, "speedChange")
                  if (c.get("vMax") or "").replace(".", "", 1).isdigit()]
        key = tuple(sorted((names[begin[0]], names[end[0]])))
        sections.setdefault(key, []).append((abs(end[1] - begin[1]) / 1000, speeds))

    # Points without coordinates are laid out on a grid
    drawn = drawing_positions(coordinates)
    spare = [n for n in names.values() if n not in drawn]
    for i, name in enumerate(spare):
        drawn[name] = (80 + 120 * (i % 6), 80 + 100 * (i // 6))

    tracks = []
    for (a, b), routes in sorted(sections.items()):
        entry = {"from": a, "to": b}
        length = max(r[0] for r in routes)
        if length:
            entry["length_km"] = round(length, 3)
        speeds = [s for _, found in routes for s in found]
        if speeds:
            entry["speed_kmh"] = min(speeds)
        if len(routes) > 1:
            entry["tracks"] = len(routes)
        tracks.append(entry)

    return {
        "name": "railML import",
        "description": "Imported from railML infrastructure data.",
        "stations": [{"name": n, "x": x, "y": y} for n, (x, y) in sorted(drawn.items())],
        "tracks": tracks,
        "trains": [],
    }
