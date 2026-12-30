"""
Smart Rail Importer Helpers.

Geography shared by the importers.
"""

import math
from typing import Dict, Tuple

EARTH_RADIUS_KM = 6371.0


def haversine_km(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    """Great-circle distance between two (latitude, longitude) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def drawing_positions(
    coordinates: Dict[str, Tuple[float, float]], width: int = 800, height: int = 650, margin: int = 60
) -> Dict[str, Tuple[int, int]]:
    """Scales (latitude, longitude) points to screen positions, north up."""
    if not coordinates:
        return {}
    squeeze = math.cos(math.radians(sum(lat for lat, _ in coordinates.values()) / len(coordinates)))
    flat = {name: (lon * squeeze, -lat) for name, (lat, lon) in coordinates.items()}
    min_x, min_y = min(x for x, _ in flat.values()), min(y for _, y in flat.values())
    span_x = max(x for x, _ in flat.values()) - min_x
    span_y = max(y for _, y in flat.values()) - min_y
    scale = min(width / span_x if span_x else math.inf, height / span_y if span_y else math.inf)
    scale = 1.0 if scale == math.inf else scale
    return {
        name: (int(margin + (x - min_x) * scale), int(margin + (y - min_y) * scale))
        for name, (x, y) in flat.items()
    }


def unique_name(wanted: str, taken: set) -> str:
    """Returns the name, numbered if it is already used."""
    name, number = wanted.strip() or "Unnamed", 2
    while name in taken:
        name = f"{wanted.strip()} {number}"
        number += 1
    taken.add(name)
    return name
