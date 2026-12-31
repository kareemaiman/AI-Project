"""
Fetches a place's railway from OpenStreetMap and turns it into a map file.

Nominatim finds the place by name and an Overpass server returns its track and
stations. Both are free shared services: one search per click, nothing in bulk.
OpenStreetMap holds no timetables, so the map has no trains.
"""

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple
from core.config_manager import ConfigManager
from importers.osm import import_osm


class ImportFailed(Exception):
    """A problem worth showing to the user, as a template so it can be translated."""

    def __init__(self, template: str, **values):
        super().__init__(template.format(**values) if values else template)
        self.template, self.values = template, values


@dataclass
class Place:
    """One match for a typed name."""
    label: str
    osm_type: str  # "relation", "way" or "node"
    osm_id: int
    bbox: Tuple[float, float, float, float]  # South, west, north, east

    @property
    def short_name(self) -> str:
        """The first part of the label."""
        return self.label.split(",")[0].strip()


def fetch(cfg: ConfigManager, url: str, form: Optional[dict] = None,
          opener: Callable = urllib.request.urlopen, language: str = "en") -> bytes:
    """Downloads a page, sending form data as a POST."""
    body = urllib.parse.urlencode(form).encode() if form else None
    request = urllib.request.Request(url, body, {
        "User-Agent": cfg.get("import", "user_agent"), "Accept-Language": language})
    limit = cfg.get("import", "max_download_mb") * 1024 * 1024
    try:
        with opener(request, timeout=cfg.get("import", "timeout_seconds")) as response:
            data = response.read(limit + 1)
    except OSError as error:  # Covers HTTP errors and time-outs
        raise ImportFailed("Could not reach {host}: {error}", host=urllib.parse.urlsplit(url).netloc,
                           error=error) from error
    if len(data) > limit:
        raise ImportFailed("That area is too large to download. Try a city or a region.")
    return data


def search_places(cfg: ConfigManager, text: str, opener: Callable = urllib.request.urlopen,
                  language: str = "en") -> List[Place]:
    """Places matching a typed city, region or country."""
    if not text.strip():
        return []
    query = urllib.parse.urlencode({"q": text.strip(), "format": "jsonv2", "limit": 6})
    found = json.loads(fetch(cfg, f"{cfg.get('import', 'geocoder_url')}?{query}", opener=opener, language=language))
    places = []
    for item in found:
        south, north, west, east = map(float, item["boundingbox"])
        places.append(Place(item["display_name"], item["osm_type"], int(item["osm_id"]),
                            (south, west, north, east)))
    return places


def overpass_query(place: Place, include_urban: bool, timeout: int) -> str:
    """The request for a place's track and stations."""
    lines = "rail|subway|light_rail|tram|monorail|narrow_gauge" if include_urban else "rail"
    stops = "station|halt|tram_stop" if include_urban else "station|halt"
    offset = {"relation": 3_600_000_000, "way": 2_400_000_000}.get(place.osm_type)
    if offset:  # Has an outline to search inside
        prefix, where = f"area(id:{offset + place.osm_id})->.a;", "(area.a)"
    else:
        prefix, where = "", "({},{},{},{})".format(*place.bbox)
    return (f'[out:json][timeout:{timeout}];{prefix}(way["railway"~"^({lines})$"]{where};'
            f'node["railway"~"^({stops})$"]{where};);(._;>;);out body;')


def file_stem(name: str) -> str:
    """A safe file name for a place."""
    kept = "".join(c if c.isalnum() or c == "-" else "_" for c in name.strip().lower())
    return "_".join(part for part in kept.split("_") if part) or "imported"


def import_place(cfg: ConfigManager, place: Place, maps_dir, include_urban: bool = False,
                 opener: Callable = urllib.request.urlopen) -> Tuple[Path, dict]:
    """
    Downloads a place's railway and writes a new map file, never replacing one.

    Returns:
        Tuple[Path, dict]: The file written and its contents.
    """
    query = overpass_query(place, include_urban, cfg.get("import", "timeout_seconds"))
    raw = fetch(cfg, cfg.get("import", "overpass_url"), {"data": query}, opener)
    stem = file_stem(place.short_name)
    cache = Path(cfg.get("import", "cache_dir"))
    cache.mkdir(parents=True, exist_ok=True)
    extract = cache / f"{stem}.json"
    extract.write_bytes(raw)
    try:
        answer = json.loads(raw)
        data = import_osm(str(extract), include_urban=include_urban)
    except ValueError as error:
        raise ImportFailed("The server's answer could not be read. Try again later.") from error
    if not data["tracks"]:  # A "remark" is how Overpass reports a time-out
        if answer.get("remark"):
            raise ImportFailed("{remark}", remark=answer["remark"])
        raise ImportFailed("No connected railway with named stations was found there.")

    data["name"] = place.short_name
    maps_dir = Path(maps_dir)
    target, number = maps_dir / f"{stem}.json", 2
    while target.exists():
        target, number = maps_dir / f"{stem}_{number}.json", number + 1
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return target, data
