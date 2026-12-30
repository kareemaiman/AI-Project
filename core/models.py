"""
Smart Rail Core Models & Topology Representation.

Defines the mathematical data structures for graph stations and track edges,
atomic scheduled reservations, dynamic train agents, and route manifests.
"""

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional, Tuple
import networkx as nx


@dataclass
class ScheduleEvent:
    """Represents an atomic time-locked reservation on a track segment."""
    train_id: int
    source: str
    target: str
    start_time: int
    end_time: int
    color: Tuple[int, int, int] = (200, 200, 200)
    first_of_trip: bool = False
    last_of_trip: bool = False


@dataclass
class TrainAgent:
    """Holds the runtime physics and state machine of a single active train."""
    id: int
    color: Tuple[int, int, int]
    current_node: str

    schedule_queue: Deque[ScheduleEvent] = field(default_factory=deque)
    current_event: Optional[ScheduleEvent] = None

    visual_pos: Tuple[float, float] = (0.0, 0.0)
    status: str = "WAITING"  # "MOVING", "WAITING", "DELAYED", "ARRIVED"

    total_wait: int = 0
    total_journey_time: int = 0
    trips_completed: int = 0
    delay_accumulated: int = 0

    on_network: bool = False  # False while off the network, so it is not drawn
    platform_until: int = 0  # Tick at which an arrived train leaves its last platform


@dataclass
class RouteConfig:
    """Configuration manifest for a train's requested sequence of stops and priority."""
    train_id: int
    stops: List[str]
    color: Tuple[int, int, int]
    start_delay: int = 0  # Seconds
    priority: int = 2  # 1 = Express (Highest), 2 = Standard, 3 = Freight (Lowest)
    max_speed_kmh: Optional[float] = None  # None: only the track limits the train


class RailwayGraph:
    """
    Railway network topology manager backed by an undirected NetworkX Graph.
    Manages station nodes with 2D coordinates and track edges with traversal weights.
    """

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
        self.default_speed_kmh = default_speed_kmh
        self.km_per_unit = km_per_unit

    def add_station(self, name: str, x: int, y: int, platforms: Optional[int] = None) -> bool:
        """Adds a station node at coordinate (x, y)."""
        cleaned_name = name.strip()
        if not cleaned_name:
            return False
        self.graph.add_node(cleaned_name, pos=(x, y))
        self.cached_pos[cleaned_name] = (x, y)
        if platforms is not None:
            self.platforms[cleaned_name] = max(1, int(platforms))
        return True

    def add_track(
        self, u: str, v: str,
        length_km: Optional[float] = None,
        speed_kmh: Optional[float] = None
    ) -> bool:
        """
        Connects two stations with an undirected track segment.

        Its weight is the run time in seconds at the speed limit. A missing length is
        derived from the drawing distance.
        """
        if u == v or u not in self.cached_pos or v not in self.cached_pos:
            return False
        given = {k: float(x) for k, x in (("length_km", length_km), ("speed_kmh", speed_kmh)) if x is not None}
        if any(x <= 0 for x in given.values()):
            raise ValueError(f"Track {u} - {v} needs a positive length and speed")
        x1, y1 = self.cached_pos[u]
        x2, y2 = self.cached_pos[v]
        length = given.get("length_km", math.hypot(x2 - x1, y2 - y1) * self.km_per_unit)
        speed = given.get("speed_kmh", self.default_speed_kmh)
        self.graph.add_edge(u, v, length_km=length, speed_kmh=speed, given=given)
        self.graph.edges[u, v]["weight"] = self.run_time(u, v)
        return True

    def run_time(self, u: str, v: str, max_speed_kmh: Optional[float] = None) -> int:
        """Whole seconds to run a segment, limited by both the track and the train."""
        edge = self.graph.edges[u, v]
        speed = min(edge["speed_kmh"], max_speed_kmh or math.inf)
        return max(1, math.ceil(edge["length_km"] * 3600 / speed - 1e-9))

    def remove_station(self, name: str) -> bool:
        """Removes a station and all connected tracks from the graph."""
        if name in self.graph:
            self.graph.remove_node(name)
            self.cached_pos.pop(name, None)
            self.platforms.pop(name, None)
            return True
        return False

    def remove_track(self, u: str, v: str) -> bool:
        """Removes an undirected track between stations u and v."""
        if self.graph.has_edge(u, v):
            self.graph.remove_edge(u, v)
            return True
        return False

    def has_station(self, name: str) -> bool:
        """Checks if a station exists in the graph."""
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
        """Returns all undirected track segments in the network."""
        return list(self.graph.edges())

    def get_pos(self, node_name: str) -> Tuple[int, int]:
        """Returns the world-space coordinate of a given station."""
        return self.cached_pos.get(node_name, (0, 0))

    def clear(self) -> None:
        """Clears all stations and tracks from the network."""
        self.graph.clear()
        self.cached_pos.clear()
        self.platforms.clear()
