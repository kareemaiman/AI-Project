"""
Smart Rail Map File Format.

Converts between the JSON structure of a map file and the network and manifests.
Map files give times in minutes; everything in memory is seconds.
"""

from typing import Dict, Tuple
from core.models import RailwayGraph, RouteConfig

TRACK_KEYS = ("length_km", "speed_kmh", "tracks", "blocks", "gradient_permille", "bidirectional")
TRAIN_KEYS = ("max_speed_kmh", "acceleration_ms2", "braking_ms2", "length_m", "layover_s")
CALL_KEYS = (("dwell_min", "dwell"), ("arrive_min", "arrive"), ("depart_min", "depart"))


def _seconds(minutes: float) -> int:
    """Converts file minutes to seconds."""
    return int(round(float(minutes) * 60))


def graph_from_dict(data: dict, default_speed_kmh: float = 100.0) -> RailwayGraph:
    """Builds the network, including planned closures, from map file data."""
    graph = RailwayGraph(default_speed_kmh, float(data.get("km_per_unit", 1.0)))
    for s in data.get("stations", []):
        graph.add_station(
            s["name"], int(s["x"]), int(s["y"]), s.get("platforms"),
            s.get("platform_lengths_m"), s.get("sidings_m"), bool(s.get("junction", False))
        )
        if "demand" in s:
            graph.demand[s["name"].strip()] = max(0.0, float(s["demand"]))
        if s.get("local_name"):
            graph.local_names[s["name"].strip()] = s["local_name"]
    for track in data.get("tracks", []):
        if isinstance(track, dict):
            graph.add_track(track["from"], track["to"], **{k: track[k] for k in TRACK_KEYS if k in track})
        else:
            graph.add_track(*track)
    for c in data.get("closures", []):
        times = _seconds(c["from_min"]), _seconds(c["to_min"])
        if "track" in c:
            graph.close_track(*c["track"], *times)
        else:
            graph.close_station(c["station"], *times)
    return graph


def trains_from_dict(data: dict, graph: RailwayGraph) -> Dict[int, RouteConfig]:
    """Reads the train manifests, dropping stops the network does not have."""
    trains: Dict[int, RouteConfig] = {}
    for t in data.get("trains", []):
        tid = int(t["id"])
        stops = [s for s in t.get("stops", []) if graph.has_station(s)]
        if len(stops) < 2:
            continue
        trains[tid] = RouteConfig(
            tid, stops, tuple(t.get("color", [255, 70, 70])),
            # "start_delay" is the older key for the same thing
            max(0, _seconds(t.get("start_delay_min", t.get("start_delay", 0)))),
            int(t.get("priority", 2)),
            calls={
                int(c["stop_index"]): {new: _seconds(c[old]) for old, new in CALL_KEYS if old in c}
                for c in t.get("calls", [])
            },
            connections=[
                {"station": c["station"], "from_train": int(c["from_train"]),
                 "min_transfer": _seconds(c.get("min_transfer_min", 0))}
                for c in t.get("connections", [])
            ],
            repeat=t.get("repeat", "return"),
            **{k: float(t[k]) for k in TRAIN_KEYS if k in t}
        )
    return trains


def _station_entry(graph: RailwayGraph, name: str, pos: Tuple[int, int]) -> dict:
    """File form of one station, omitting defaults."""
    entry = {"name": name, "x": pos[0], "y": pos[1]}
    for key, table in (("platforms", graph.platforms), ("platform_lengths_m", graph.platform_lengths),
                       ("sidings_m", graph.sidings)):
        if name in table:
            entry[key] = table[name]
    if name in graph.junctions:
        entry["junction"] = True
    if name in graph.demand:
        entry["demand"] = graph.demand[name]
    if name in graph.local_names:
        entry["local_name"] = graph.local_names[name]
    return entry


def _train_entry(cfg: RouteConfig) -> dict:
    """File form of one train, omitting defaults."""
    entry = {
        "id": cfg.train_id, "stops": cfg.stops, "color": list(cfg.color),
        "start_delay_min": cfg.start_delay / 60, "priority": cfg.priority,
    }
    entry.update({k: getattr(cfg, k) for k in TRAIN_KEYS if getattr(cfg, k)})
    if cfg.calls:
        entry["calls"] = [
            {"stop_index": i, **{old: call[new] / 60 for old, new in CALL_KEYS if new in call}}
            for i, call in sorted(cfg.calls.items())
        ]
    if cfg.connections:
        entry["connections"] = [
            {"station": c["station"], "from_train": c["from_train"],
             "min_transfer_min": c.get("min_transfer", 0) / 60}
            for c in cfg.connections
        ]
    if cfg.repeat != "return":
        entry["repeat"] = cfg.repeat
    return entry


def scenario_to_dict(
    name: str, description: str, graph: RailwayGraph, trains: Dict[int, RouteConfig]
) -> dict:
    """Produces the complete map file structure."""
    closures = []
    for kind, key, start, end in graph.closures:
        where = {"track": sorted(key)} if kind == "track" else {"station": key}
        closures.append({**where, "from_min": start / 60, "to_min": end / 60})
    return {
        "name": name,
        "description": description,
        "km_per_unit": graph.km_per_unit,
        "stations": [_station_entry(graph, n, p) for n, p in graph.cached_pos.items()],
        "tracks": [
            {"from": attrs["uphill_from"], "to": v if attrs["uphill_from"] == u else u, **attrs["given"]}
            if attrs["given"] else [u, v]
            for u, v, attrs in graph.graph.edges(data=True)
        ],
        "closures": closures,
        "trains": [_train_entry(cfg) for cfg in trains.values()],
    }
