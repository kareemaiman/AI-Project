"""
Smart Rail Railway Network.

Stations (platforms, sidings, junctions) and the track sections joining them
(parallel tracks, signalling blocks, speed limits, gradients, closures).
"""

import math
from typing import Dict, List, Optional, Set, Tuple
import networkx as nx
from core.physics import gradient_rates, run_seconds

StationTrack = Tuple[str, float]  # ("platform" | "siding" | "through", length in metres)
Closure = Tuple[str, object, int, int]  # ("track" | "station", key, from second, to second)


class RailwayGraph:
    """Undirected network of stations and track sections, backed by NetworkX."""

    def __init__(self, default_speed_kmh: float = 100.0, km_per_unit: float = 1.0):
        """
        Initializes an empty network.

        Args:
            default_speed_kmh: Speed limit of tracks that do not set one.
            km_per_unit: Kilometres per drawing unit, for tracks without a length.
        """
        self.graph: nx.Graph = nx.Graph()
        self.cached_pos: Dict[str, Tuple[int, int]] = {}
        self.platforms: Dict[str, int] = {}  # Only stations that differ from the default
        self.platform_lengths: Dict[str, List[float]] = {}
        self.sidings: Dict[str, List[float]] = {}
        self.junctions: Set[str] = set()
        self.demand: Dict[str, float] = {}  # Passenger weight of stations that are not 1
        self.local_names: Dict[str, str] = {}  # Name in the local script, for display
        self.closures: List[Closure] = []
        self.default_speed_kmh = default_speed_kmh
        self.km_per_unit = km_per_unit

    def add_station(
        self, name: str, x: int, y: int,
        platforms: Optional[int] = None,
        platform_lengths: Optional[List[float]] = None,
        sidings: Optional[List[float]] = None,
        junction: bool = False
    ) -> bool:
        """
        Adds a station at drawing position (x, y).

        Args:
            platforms: Number of platforms of unlimited length.
            platform_lengths: Length of each platform in metres; overrides platforms.
            sidings: Length of each siding in metres. Trains may wait but not call there.
            junction: A junction is passed through; trains cannot stop or call there.
        """
        cleaned = name.strip()
        if not cleaned:
            return False
        self.graph.add_node(cleaned, pos=(x, y))
        self.cached_pos[cleaned] = (x, y)
        if platforms is not None:
            self.platforms[cleaned] = max(1, int(platforms))
        if platform_lengths:
            self.platform_lengths[cleaned] = [float(m) for m in platform_lengths]
        if sidings:
            self.sidings[cleaned] = [float(m) for m in sidings]
        if junction:
            self.junctions.add(cleaned)
        return True

    def station_tracks(self, name: str, default_platforms: int) -> List[StationTrack]:
        """Lists the places a train can occupy at a station."""
        if name in self.junctions:
            return [("through", math.inf)]
        lengths = self.platform_lengths.get(name)
        if not lengths:
            lengths = [math.inf] * max(1, self.platforms.get(name, default_platforms))
        tracks = [("platform", m) for m in lengths]
        return tracks + [("siding", m) for m in self.sidings.get(name, [])]

    def add_track(
        self, u: str, v: str,
        length_km: Optional[float] = None,
        speed_kmh: Optional[float] = None,
        tracks: Optional[int] = None,
        blocks: Optional[int] = None,
        gradient_permille: Optional[float] = None,
        bidirectional: Optional[bool] = None
    ) -> bool:
        """
        Joins two stations.

        Args:
            length_km: Section length; derived from the drawing distance if missing.
            speed_kmh: Speed limit.
            tracks: Parallel running lines. With two or more, lines alternate direction.
            blocks: Equal signalling blocks, letting trains follow each other closely.
            gradient_permille: Rise per thousand going from u to v (negative is downhill).
            bidirectional: Allow every parallel line to be used both ways.
        """
        if u == v or u not in self.cached_pos or v not in self.cached_pos:
            return False
        given = {
            "length_km": length_km, "speed_kmh": speed_kmh, "tracks": tracks, "blocks": blocks,
            "gradient_permille": gradient_permille, "bidirectional": bidirectional,
        }
        given = {k: x for k, x in given.items() if x is not None}
        for key in ("length_km", "speed_kmh", "tracks", "blocks"):
            if key in given and given[key] <= 0:
                raise ValueError(f"Track {u} - {v}: {key} must be positive")

        x1, y1 = self.cached_pos[u]
        x2, y2 = self.cached_pos[v]
        self.graph.add_edge(
            u, v,
            length_km=float(given.get("length_km", math.hypot(x2 - x1, y2 - y1) * self.km_per_unit)),
            speed_kmh=float(given.get("speed_kmh", self.default_speed_kmh)),
            tracks=int(given.get("tracks", 1)),
            blocks=int(given.get("blocks", 1)),
            gradient_permille=float(given.get("gradient_permille", 0.0)),
            bidirectional=bool(given.get("bidirectional", False)),
            uphill_from=u,
            given=given
        )
        self.graph.edges[u, v]["weight"] = max(self.run_time(u, v), self.run_time(v, u))
        return True

    def gradient(self, u: str, v: str) -> float:
        """Gradient in permille when travelling from u to v."""
        edge = self.graph.edges[u, v]
        return edge["gradient_permille"] * (1 if edge["uphill_from"] == u else -1)

    def lines_for(self, u: str, v: str) -> List[int]:
        """Indices of the parallel lines a train may use from u to v."""
        edge = self.graph.edges[u, v]
        count = edge["tracks"]
        if count == 1 or edge["bidirectional"]:
            return list(range(count))
        return list(range(0 if u < v else 1, count, 2))

    def run_time(
        self, u: str, v: str,
        max_speed_kmh: Optional[float] = None,
        acceleration: Optional[float] = None,
        braking: Optional[float] = None
    ) -> int:
        """
        Whole seconds to run from u to v, limited by both the track and the train.

        Pass acceleration (m/s²) if the train starts from rest, and braking if it
        stops at the far end. Without them it enters or leaves at full speed.
        """
        edge = self.graph.edges[u, v]
        speed = min(edge["speed_kmh"], max_speed_kmh or math.inf) / 3.6
        up, down = gradient_rates(acceleration or 1.0, braking or 1.0, self.gradient(u, v))
        seconds = run_seconds(
            edge["length_km"] * 1000, speed,
            up if acceleration else None, down if braking else None
        )
        return max(1, math.ceil(seconds - 1e-9))

    def close_track(self, u: str, v: str, start: int, end: int) -> None:
        """Closes a track section between two times (seconds)."""
        self.closures.append(("track", frozenset((u, v)), int(start), int(end)))

    def close_station(self, name: str, start: int, end: int) -> None:
        """Closes a station between two times (seconds)."""
        self.closures.append(("station", name, int(start), int(end)))

    def remove_station(self, name: str) -> bool:
        """Removes a station and all connected tracks."""
        if name not in self.graph:
            return False
        self.graph.remove_node(name)
        for table in (self.cached_pos, self.platforms, self.platform_lengths, self.sidings,
                      self.local_names, self.demand):
            table.pop(name, None)
        self.junctions.discard(name)
        return True

    def remove_track(self, u: str, v: str) -> bool:
        """Removes the section between u and v."""
        if self.graph.has_edge(u, v):
            self.graph.remove_edge(u, v)
            return True
        return False

    def has_station(self, name: str) -> bool:
        """Checks if a station exists."""
        return name in self.cached_pos

    def parse_route(self, text: str) -> Tuple[List[str], List[str]]:
        """
        Parses typed station names separated by commas or spaces.

        Names may contain spaces: the longest matching station name wins, and a comma
        always ends a name.

        Returns:
            Tuple[List[str], List[str]]: (Known stops in order, unrecognised words)
        """
        stops: List[str] = []
        unknown: List[str] = []
        for chunk in text.split(","):
            words = chunk.split()
            i = 0
            while i < len(words):
                for end in range(len(words), i, -1):
                    name = " ".join(words[i:end])
                    if self.has_station(name):
                        stops.append(name)
                        i = end
                        break
                else:
                    unknown.append(words[i])
                    i += 1
        return stops, unknown

    def get_all_edges(self) -> List[Tuple[str, str]]:
        """Returns all track sections."""
        return list(self.graph.edges())

    def get_pos(self, node_name: str) -> Tuple[int, int]:
        """Returns the drawing position of a station."""
        return self.cached_pos.get(node_name, (0, 0))

    def clear(self) -> None:
        """Clears the whole network."""
        self.graph.clear()
        for table in (self.cached_pos, self.platforms, self.platform_lengths, self.sidings,
                      self.junctions, self.closures, self.local_names, self.demand):
            table.clear()
