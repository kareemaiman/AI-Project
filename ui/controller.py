"""
Application state and actions, independent of any widget.

The window and its panels call these methods and redraw when the signals fire.
"""

from copy import deepcopy
from dataclasses import replace
from typing import Dict, List, Optional, Tuple
from PySide6.QtCore import QObject, Signal
from core.config_manager import ConfigManager
from core.models import RailwayGraph, RouteConfig, ScheduleEvent, TrainAgent
from core.scenario_manager import ScenarioManager
from core.simulation_engine import SimulationEngine
from generators.fleet import RoutesTooLong, generate_random_trains
from generators.map_generator import generate_random_map
from ui.i18n import station_name, tr


class Controller(QObject):
    """Owns the network, the trains and the simulation."""

    network_changed = Signal()  # Stations or tracks changed
    map_replaced = Signal()  # A different network was opened
    trains_changed = Signal()
    state_changed = Signal()  # Run, pause or stop
    selection_changed = Signal()
    history_changed = Signal()
    message = Signal(str)

    def __init__(self, cfg: ConfigManager, maps_dir: str = "data/maps"):
        super().__init__()
        self.cfg = cfg
        self.scenario_mgr = ScenarioManager(maps_dir)
        self.graph = RailwayGraph(cfg.get("simulation", "default_speed_kmh", 100.0))
        self.engine = SimulationEngine(self.graph, cfg)
        self.train_agents: Dict[int, TrainAgent] = {}
        self.trains: Dict[int, RouteConfig] = {}
        self.planned_events: List[ScheduleEvent] = []
        self.scenario_name = ""
        self.selected_train: Optional[int] = None
        self.paused = False
        self.unsaved = False
        self.history: list = []  # (network, trains) before each edit

    # --- State ---
    @property
    def editing(self) -> bool:
        """True while no simulation is loaded, so the network and trains may change."""
        return self.engine.mode == "EDITOR"

    @property
    def state(self) -> str:
        """'stopped', 'running' or 'paused'."""
        if self.editing:
            return "stopped"
        return "paused" if self.paused else "running"

    def shown(self, station: str) -> str:
        """The station's name as the current language shows it."""
        return station_name(self.graph, station)

    def select_train(self, train_id: Optional[int]) -> None:
        """Highlights a train everywhere."""
        if train_id != self.selected_train:
            self.selected_train = train_id
            self.selection_changed.emit()

    # --- Undo ---
    UNDO_LIMIT = 100

    @property
    def can_undo(self) -> bool:
        """True if there is an edit that can be taken back now."""
        return self.editing and bool(self.history)

    def _remember(self) -> None:
        """Keeps a copy of the network and trains from before an edit."""
        self.history.append((deepcopy(self.graph), deepcopy(self.trains)))
        del self.history[:-self.UNDO_LIMIT]
        self.history_changed.emit()

    def undo(self) -> None:
        """Takes back the latest edit to the network or the trains."""
        if not self.can_undo:
            return
        graph, trains = self.history.pop()
        trains_differ = trains != self.trains
        self.graph, self.trains, self.unsaved = graph, trains, True
        if self.selected_train not in trains:
            self.selected_train = None
        self.engine.update_graph(graph)
        self.network_changed.emit()
        if trains_differ:  # Otherwise a half-filled train form stays as it is
            self.trains_changed.emit()
        self.history_changed.emit()
        self.message.emit(tr("Undone."))

    # --- Maps ---
    def _adopt(self, graph: RailwayGraph, trains: Dict[int, RouteConfig], name: str) -> None:
        self.graph, self.trains, self.scenario_name = graph, trains, name
        self.selected_train, self.paused, self.unsaved = None, False, False
        self.engine.update_graph(graph)
        self.engine.reset(self.train_agents, self.planned_events)
        self.history.clear()
        self.history_changed.emit()
        self.map_replaced.emit()
        self.network_changed.emit()
        self.trains_changed.emit()
        self.state_changed.emit()

    def map_names(self) -> List[str]:
        """Names of the saved maps."""
        return self.scenario_mgr.scan_scenarios()

    def load_map(self, name: str) -> None:
        """Opens a saved map."""
        speed = self.cfg.get("simulation", "default_speed_kmh", 100.0)
        graph, trains, msg = self.scenario_mgr.load_scenario(name, default_speed_kmh=speed)
        self._adopt(graph, trains, name.upper())
        self.message.emit(tr("Loaded {name}", name=name.upper()) if msg.startswith("Loaded") else msg)

    def _fleet(self, graph: RailwayGraph, count: int, low: int, high: int) -> Dict[int, RouteConfig]:
        return generate_random_trains(graph, count, low, high,
                                      self.cfg.get_preset_train_colors(), first_id=101)

    def _too_long(self, error: RoutesTooLong) -> None:
        self.message.emit(tr("The longest route here has {count} stations. Lower the minimum.",
                             count=error.longest))

    def random_map(self, count: int = 8, low: int = 2, high: int = 5) -> bool:
        """Opens a generated network with random trains."""
        stations = max(10, min(40, 3 * low))  # Longer routes need a bigger network
        scale = max(1.0, (stations / 14) ** 0.5)
        longest = 0
        for _ in range(30):  # Some layouts have no route long enough
            graph, _ = generate_random_map(stations, int(800 * scale), int(600 * scale))
            try:
                trains = self._fleet(graph, count, low, high)
            except RoutesTooLong as error:
                longest = max(longest, error.longest)
                continue
            self._adopt(graph, trains, "RANDOM")
            self.unsaved = True
            self.message.emit(tr("Generated a random network."))
            return True
        self._too_long(RoutesTooLong(longest))
        return False

    def random_trains(self, count: int, low: int, high: int) -> bool:
        """Replaces the trains on this network with random ones."""
        if not self.editing:
            return False
        try:
            trains = self._fleet(self.graph, count, low, high)
        except RoutesTooLong as error:
            self._too_long(error)
            return False
        if not trains:
            self.message.emit(tr("Link at least two stations first."))
            return False
        self._remember()
        self.trains, self.selected_train, self.unsaved = trains, None, True
        self.trains_changed.emit()
        self.message.emit(tr("Generated {count} trains.", count=len(trains)))
        return True

    def map_exists(self, name: str) -> bool:
        """True if saving under this name would overwrite a map."""
        safe = "".join(c for c in name.strip() if c.isalnum() or c in "_-")
        return safe.upper() in self.map_names()

    def save_map(self, name: str) -> bool:
        """Writes the network and trains to the maps folder."""
        ok, msg = self.scenario_mgr.save_scenario(name, self.graph, self.trains)
        if ok:
            self.unsaved = False
            safe = "".join(c for c in name.strip() if c.isalnum() or c in "_-")
            self.scenario_name = safe.upper() or "CUSTOM_MAP"
            self.network_changed.emit()
            msg = tr("Saved “{name}”.", name=safe)
        self.message.emit(msg)
        return ok

    # --- Network editing ---
    def _network_edited(self, msg: str) -> None:
        self.unsaved = True
        self.network_changed.emit()
        self.message.emit(msg)

    def add_station(self, name: str, x: float, y: float) -> bool:
        """Adds a station; names must be unique."""
        name = name.strip()
        if not self.editing or not name:
            return False
        if self.graph.has_station(name):
            self.message.emit(tr("There is already a station called {name}.", name=name))
            return False
        self._remember()
        self.graph.add_station(name, round(x), round(y))
        self._network_edited(tr("Added {name}.", name=name))
        return True

    def add_track(self, a: str, b: str) -> bool:
        """Joins two stations that are not yet joined."""
        if not self.editing or self.graph.graph.has_edge(a, b):
            self.message.emit(tr("{a} and {b} are already linked.", a=self.shown(a), b=self.shown(b)))
            return False
        if a == b or not (self.graph.has_station(a) and self.graph.has_station(b)):
            return False
        self._remember()
        self.graph.add_track(a, b)
        self._network_edited(tr("Linked {a} and {b}.", a=self.shown(a), b=self.shown(b)))
        return True

    def delete_station(self, name: str) -> None:
        """Removes a station and its tracks."""
        if self.editing and self.graph.has_station(name):
            self._remember()
            shown = self.shown(name)
            self.graph.remove_station(name)
            self._network_edited(tr("Deleted {name}.", name=shown))

    def delete_track(self, a: str, b: str) -> None:
        """Removes one track section."""
        if self.editing and self.graph.graph.has_edge(a, b):
            self._remember()
            self.graph.remove_track(a, b)
            self._network_edited(tr("Deleted the track {a} – {b}.", a=self.shown(a), b=self.shown(b)))

    # --- Trains ---
    def next_train_id(self) -> int:
        """The lowest unused number from 101."""
        number = 101
        while number in self.trains:
            number += 1
        return number

    def save_train(self, train_id: int, stops: List[str], color: Tuple[int, int, int],
                   delay_min: int, priority: int) -> bool:
        """Adds a train, or updates the one with this number."""
        if not self.editing:
            return False
        unknown = [s for s in stops if not self.graph.has_station(s)]
        if unknown:
            self.message.emit(tr("Unknown station: {names}", names=", ".join(unknown)))
            return False
        if len(stops) < 2:
            self.message.emit(tr("A route needs at least two stops."))
            return False
        values = {"stops": list(stops), "color": tuple(color), "start_delay": max(0, delay_min) * 60,
                  "priority": max(1, min(3, priority))}
        old = self.trains.get(train_id)
        if old:  # The form does not edit performance or timetable, so keep them
            new = replace(old, **values)
            if values["stops"] != old.stops:  # Timetable entries refer to the old stops
                new = replace(new, calls={}, connections=[])
        else:
            new = RouteConfig(train_id, **values)
        if new != old:
            self._remember()
        self.trains[train_id] = new
        self.unsaved = True
        self.selected_train = train_id
        self.trains_changed.emit()
        self.message.emit(tr("Train {id} saved.", id=train_id))
        return True

    def delete_train(self, train_id: int) -> None:
        """Removes one train."""
        if self.editing and train_id in self.trains:
            self._remember()
            del self.trains[train_id]
            self.selected_train, self.unsaved = None, True
            self.trains_changed.emit()
            self.message.emit(tr("Train {id} deleted.", id=train_id))

    def clear_trains(self) -> None:
        """Removes every train."""
        if self.editing and self.trains:
            self._remember()
            self.trains.clear()
            self.selected_train, self.unsaved = None, True
            self.trains_changed.emit()
            self.message.emit(tr("All trains deleted."))

    def set_demand(self, weights: Dict[str, float]) -> bool:
        """Sets how busy stations are. Only weights other than 1 are stored."""
        chosen = {name: value for name, value in weights.items() if value != 1.0}
        if not self.editing or chosen == self.graph.demand:
            return False
        self._remember()
        self.graph.demand.clear()
        self.graph.demand.update(chosen)
        self.unsaved = True
        self.network_changed.emit()
        return True

    def apply_plan(self, trains: Dict[int, RouteConfig]) -> bool:
        """Replaces the trains with a planned service."""
        if not self.editing or not trains:
            return False
        self._remember()
        self.trains, self.selected_train, self.unsaved = dict(trains), None, True
        self.trains_changed.emit()
        self.message.emit(tr("Plan applied: {count} trains.", count=len(trains)))
        return True

    # --- Simulation ---
    def set_algorithm(self, name: str) -> None:
        """Chooses the scheduler for the next run."""
        if self.editing:
            self.engine.set_algorithm(name)

    def set_speed(self, speed: float) -> None:
        """Sets simulated minutes per screen frame."""
        self.engine.sim_speed = speed

    def play_pause(self) -> None:
        """Starts, pauses or resumes."""
        if not self.editing:
            self.paused = not self.paused
        else:
            self.engine.set_algorithm(self.engine.algorithm_name)  # Picks up changed settings
            if not self.engine.start(self.trains, self.train_agents, self.planned_events):
                self.message.emit(tr("Add a train first."))
                return
            self.paused = False
            if self.engine.violations:
                self.message.emit(tr("Schedule check found {count} errors (see log).", count=len(self.engine.violations)))
            elif self.engine.unroutable_trains:
                ids = ", ".join(str(t) for t in sorted(self.engine.unroutable_trains))
                self.message.emit(tr("No route for train {ids}.", ids=ids))
        self.state_changed.emit()

    def stop(self) -> None:
        """Ends the run and returns to editing."""
        self.engine.reset(self.train_agents, self.planned_events)
        self.paused = False
        self.state_changed.emit()

    def advance_frame(self) -> bool:
        """Moves the simulation on by one screen frame. True if time passed."""
        if self.state != "running":
            return False
        engine = self.engine
        limit = self.cfg.get("simulation", "max_speed_multiplier", 10.0)
        engine.speed_accumulator = min(limit, engine.speed_accumulator + engine.sim_speed)
        moved = False
        while engine.speed_accumulator >= 1.0:
            engine.update_tick(self.train_agents, self.trains,
                               self.cfg.get("simulation", "seconds_per_frame", 60))
            engine.speed_accumulator -= 1.0
            moved = True
        return moved
