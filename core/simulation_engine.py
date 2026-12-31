"""
Smart Rail Discrete Simulation Engine & Multi-Agent Physics Stepper.

Coordinates discrete simulation ticks, dynamic train agent physics updates,
multi-algorithm deconfliction dispatching, and live telemetry tracking.
"""

import heapq
from typing import Dict, List, Set
from algorithms import ALGORITHM_REGISTRY, BaseScheduler, FirstFitScheduler
from core.config_manager import ConfigManager
from core.logger import get_logger
from core.schedule_validator import validate_schedule
from core.models import RailwayGraph, RouteConfig, ScheduleEvent, TrainAgent


class SimulationEngine:
    """Controls the discrete temporal progression and multi-agent physics loop."""

    def __init__(self, graph: RailwayGraph, config_manager: ConfigManager):
        """Initializes simulation engine with reference graph and configuration."""
        self.graph = graph
        self.cfg = config_manager
        self.mode = "EDITOR"  # "EDITOR" or "RUNNING"
        self.algorithm_name = "FIRST_FIT"

        # Instantiate default solver
        self.scheduler: BaseScheduler = FirstFitScheduler(
            self.graph,
            safety_margin=self.cfg.get("simulation", "default_safety_margin_seconds", 180)
        )
        self._apply_station_config()

        self.sim_time = 0
        self.sim_speed = float(self.cfg.get("simulation", "default_speed_multiplier", 1.0))
        self.speed_accumulator = 0.0

        # Telemetry metrics
        self.total_departure_retries = 0
        self.total_scheduling_time = 0.0
        self.scheduling_ops = 0
        self.unroutable_trains: Set[int] = set()
        self.violations: List[str] = []
        self.trips_planned: Dict[int, int] = {}

    def set_algorithm(self, algo_name: str) -> None:
        """Dynamically switches the active deconfliction algorithm solver."""
        logger = get_logger()
        algo_key = algo_name.upper()
        if algo_key in ALGORITHM_REGISTRY:
            self.algorithm_name = algo_key
            solver_cls = ALGORITHM_REGISTRY[algo_key]
            margin = self.cfg.get("simulation", "default_safety_margin_seconds", 180)
            self.scheduler = solver_cls(self.graph, safety_margin=margin)
            self._apply_station_config()
            logger.info(f"Switched active deconfliction algorithm to: {algo_key}")

    def _apply_station_config(self) -> None:
        """Passes platform and dwell settings from config to the active solver."""
        self.scheduler.default_platforms = self.cfg.get("simulation", "default_platforms", 2)
        self.scheduler.dwell = self.cfg.get("simulation", "station_dwell_seconds", 120)
        self.scheduler.acceleration = self.cfg.get("simulation", "default_acceleration_ms2", 0.5)
        self.scheduler.braking = self.cfg.get("simulation", "default_braking_ms2", 0.5)
        self.scheduler.allowance = self.cfg.get("simulation", "recovery_allowance_fraction", 0.07)

    def update_graph(self, new_graph: RailwayGraph) -> None:
        """Updates graph topology reference in both engine and scheduler."""
        self.graph = new_graph
        self.set_algorithm(self.algorithm_name)

    def reset(
        self,
        train_agents: Dict[int, TrainAgent],
        planned_events: List[ScheduleEvent]
    ) -> None:
        """Resets the simulation to editor mode and clears run states."""
        self.mode = "EDITOR"
        self.sim_time = 0
        self.speed_accumulator = 0.0
        train_agents.clear()
        self.scheduler.reset()
        planned_events.clear()
        self.total_departure_retries = 0
        self.total_scheduling_time = 0.0
        self.scheduling_ops = 0
        self.unroutable_trains.clear()
        self.violations.clear()
        self.trips_planned.clear()

    def start(
        self,
        train_route_configs: Dict[int, RouteConfig],
        train_agents: Dict[int, TrainAgent],
        planned_events: List[ScheduleEvent]
    ) -> bool:
        """
        Pre-computes 24-hour schedule and bootstraps runtime train agents.

        Returns:
            bool: True if simulation started successfully, False if no manifests exist.
        """
        if not train_route_configs:
            return False

        self.reset(train_agents, planned_events)
        day_limit = self.cfg.get("simulation", "day_window_seconds", 86400)
        loop_delay = self.cfg.get("simulation", "loop_restart_delay_seconds", 1800)

        for tid, cfg in train_route_configs.items():
            if not cfg.stops:
                continue

            start_node = cfg.stops[0]
            agent = TrainAgent(id=tid, color=cfg.color, current_node=start_node)
            agent.visual_pos = self.graph.get_pos(start_node)
            train_agents[tid] = agent
            self.scheduler.profiles[tid] = cfg

        # Pre-plan 24-hour cycle, letting the solver decide who books track first
        runnable = [cfg for cfg in train_route_configs.values() if cfg.stops]
        # A train is booked for the whole day at once, except in a regular service
        # (trains with a set layover), where trips are booked in time order.
        regular = any(cfg.layover_s for cfg in runnable)
        queue = []
        for order, cfg in enumerate(self.scheduler.planning_order(runnable)):
            when = cfg.start_delay
            queue.append(((when, order) if regular else (order, when), when, order, cfg))
        heapq.heapify(queue)
        while queue:
            _, when, order, cfg = heapq.heappop(queue)
            if when >= day_limit:
                continue
            events = self._plan_trip(cfg, when)
            if not events:
                continue
            planned_events.extend(events)
            train_agents[cfg.train_id].schedule_queue.extend(events)
            if not cfg.runs_once:
                when = events[-1].end_time + int(cfg.layover_s or loop_delay)
                heapq.heappush(queue, ((when, order) if regular else (order, when), when, order, cfg))

        self._validate_plan(train_route_configs, planned_events)
        for agent in train_agents.values():
            self._update_presence(agent)
        self.mode = "RUNNING"
        return True

    def _validate_plan(
        self,
        train_route_configs: Dict[int, RouteConfig],
        planned_events: List[ScheduleEvent]
    ) -> None:
        """Checks the pre-planned day with the independent validator and logs any breaks."""
        routable = {
            tid: cfg for tid, cfg in train_route_configs.items()
            if cfg.stops and tid not in self.unroutable_trains
        }
        # Trains whose delay is past the day window are not planned yet
        day_limit = self.cfg.get("simulation", "day_window_seconds", 86400)
        planned = {tid: c for tid, c in routable.items() if c.start_delay < day_limit}
        report = validate_schedule(
            self.graph, planned, planned_events, self.scheduler.min_headway,
            self.scheduler.dwell, self.scheduler.default_platforms,
            self.scheduler.acceleration, self.scheduler.braking
        )
        self.violations.extend(report.violations)
        for line in report.violations[:20]:
            get_logger().error(f"Schedule check failed: {line}")

    def _mark_unroutable(self, tid: int) -> None:
        """Records a train whose stops are not all connected, so it stays parked."""
        self.unroutable_trains.add(tid)
        get_logger().warning(f"Train #{tid} has no complete route between its stops.")

    def _plan_trip(self, cfg: RouteConfig, start_time: int) -> List[ScheduleEvent]:
        """Books a train's next trip, turning round if it did not end where it began."""
        tid = cfg.train_id
        trip = self.trips_planned.get(tid, 0)
        events, conflicts, dt = self.scheduler.schedule_route(
            tid, cfg.trip_stops(trip), cfg.color, start_time, cfg.priority
        )
        self.total_departure_retries += conflicts
        self.total_scheduling_time += dt
        self.scheduling_ops += 1
        if events:
            self.trips_planned[tid] = trip + 1
        else:
            self._mark_unroutable(tid)
        return events

    def schedule_agent_loop(
        self,
        tid: int,
        start_time: int,
        train_agents: Dict[int, TrainAgent],
        train_route_configs: Dict[int, RouteConfig]
    ) -> None:
        """Books the next trip of a train that has finished, unless it runs only once."""
        cfg = train_route_configs[tid]
        if not cfg.runs_once:
            train_agents[tid].schedule_queue.extend(self._plan_trip(cfg, start_time))

    def _update_presence(self, agent: TrainAgent) -> None:
        """Sets whether a train is on a track or platform right now (display only)."""
        upcoming = agent.schedule_queue[0] if agent.schedule_queue else None
        if agent.current_event or (upcoming and not upcoming.first_of_trip):
            agent.on_network = True
        elif upcoming and self.sim_time >= upcoming.start_time - self.scheduler.dwell:
            agent.on_network = True  # Boarding at the origin
            agent.visual_pos = self.graph.get_pos(upcoming.source)
        else:
            agent.on_network = self.sim_time < agent.platform_until

    def update_tick(
        self,
        train_agents: Dict[int, TrainAgent],
        train_route_configs: Dict[int, RouteConfig],
        step: int = 1
    ) -> None:
        """Advances the simulation by `step` seconds across all train agents."""
        previous = self.sim_time
        self.sim_time += step
        interval = self.cfg.get("simulation", "cleanup_interval_seconds", 3600)
        loop_delay = self.cfg.get("simulation", "loop_restart_delay_seconds", 1800)
        late_after = self.cfg.get("simulation", "delayed_status_seconds", 900)

        if self.sim_time // interval != previous // interval:
            self.scheduler.cleanup_old_reservations(self.sim_time)

        for tid, agent in train_agents.items():
            if tid in self.unroutable_trains:
                continue

            self._advance_events(agent)
            evt = agent.current_event
            if evt:
                agent.status = "MOVING"
                agent.total_journey_time += step
                t = (self.sim_time - evt.start_time) / max(1, evt.end_time - evt.start_time)
                x1, y1 = self.graph.get_pos(evt.source)
                x2, y2 = self.graph.get_pos(evt.target)
                agent.visual_pos = (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
            elif agent.schedule_queue:
                next_start = agent.schedule_queue[0].start_time
                agent.status = "DELAYED" if next_start > self.sim_time + late_after else "WAITING"
                agent.total_wait += step
            else:
                agent.status = "ARRIVED"
                self.schedule_agent_loop(
                    tid, self.sim_time + int(train_route_configs[tid].layover_s or loop_delay),
                    train_agents, train_route_configs
                )

            self._update_presence(agent)

    def _advance_events(self, agent: TrainAgent) -> None:
        """Finishes and starts movements until the agent matches the current time."""
        while True:
            evt = agent.current_event
            if evt and self.sim_time > evt.end_time:
                agent.current_node = evt.target
                agent.visual_pos = self.graph.get_pos(evt.target)
                agent.current_event = None
                agent.trips_completed += 1
                if evt.last_of_trip:
                    agent.platform_until = evt.end_time + self.scheduler.dwell
            elif not evt and agent.schedule_queue and self.sim_time >= agent.schedule_queue[0].start_time:
                agent.current_event = agent.schedule_queue.popleft()
            else:
                return
