"""
Smart Rail Core Data Models.

Scheduled movements, runtime train state and train manifests. The network itself
lives in core/network.py and is re-exported here.
"""

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional, Tuple
from core.network import RailwayGraph

__all__ = ["RailwayGraph", "ScheduleEvent", "TrainAgent", "RouteConfig"]


@dataclass
class ScheduleEvent:
    """One booked movement along a track section."""
    train_id: int
    source: str
    target: str
    start_time: int
    end_time: int
    color: Tuple[int, int, int] = (200, 200, 200)
    first_of_trip: bool = False
    last_of_trip: bool = False
    line: int = 0  # Which parallel line is used
    from_track: int = 0  # Station track at the origin (meaningful on the first movement)
    to_track: int = 0  # Station track occupied at the target


@dataclass
class TrainAgent:
    """Runtime state of one train."""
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
    platform_until: int = 0  # Time at which an arrived train leaves its last platform


@dataclass
class RouteConfig:
    """What one train is asked to do, and how it performs. Times are seconds."""
    train_id: int
    stops: List[str]
    color: Tuple[int, int, int]
    start_delay: int = 0
    priority: int = 2  # 1 = Express (Highest), 2 = Standard, 3 = Freight (Lowest)
    max_speed_kmh: Optional[float] = None  # None: only the track limits the train
    acceleration_ms2: Optional[float] = None  # None: use the configured default
    braking_ms2: Optional[float] = None
    length_m: float = 0.0  # 0: fits any platform or siding
    # Per stop index: {"dwell": s, "arrive": booked s, "depart": earliest booked s}
    calls: Dict[int, Dict[str, int]] = field(default_factory=dict)
    # Each: {"station": name, "from_train": id, "min_transfer": s}
    connections: List[Dict] = field(default_factory=list)
    layover_s: float = 0.0  # Turnaround at the end of a trip; 0: the configured default
    repeat: str = "return"  # "return": shuttle back and forth; "once": run a single trip

    @property
    def runs_once(self) -> bool:
        """Timetabled or connecting trains describe one particular trip."""
        timed = any("arrive" in c or "depart" in c for c in self.calls.values())
        return self.repeat == "once" or timed or bool(self.connections)

    def trip_stops(self, trip: int) -> List[str]:
        """
        Stops for the given trip number (0 is the first).

        A train that does not end where it began turns round and runs back, so it
        never jumps between stations.
        """
        if trip % 2 and self.stops and self.stops[0] != self.stops[-1]:
            return self.stops[::-1]
        return list(self.stops)
