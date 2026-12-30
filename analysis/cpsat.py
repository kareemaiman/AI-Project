"""
Smart Rail Exact Planner (OR-Tools CP-SAT).

Chooses every departure, stop, running line and station track at once, minimising the
same priority-weighted journey time as analysis/optimiser.py, with first-fit as the
baseline and starting point.

What "optimal" means here: best for this model, which plans one trip per train over
the shortest path for each leg. It does not choose other routes or return trips.
Needs the optional ortools package (requirements-exact.txt).
"""

import dataclasses
import math
from dataclasses import dataclass
from typing import Dict, List
from ortools.sat.python import cp_model
from core.config_manager import ConfigManager
from analysis.cpsat_rules import add_line_rules, add_station_rules
from core.models import RailwayGraph, RouteConfig, ScheduleEvent
from analysis.optimiser import WEIGHTS, journey_cost
from core.schedule_validator import validate_schedule
from core.simulation_engine import SimulationEngine


@dataclass
class ExactResult:
    """Outcome of an exact solve. Costs are weighted seconds."""
    events: List[ScheduleEvent]
    cost: float
    baseline: float
    bound: float  # No plan in this model can cost less
    optimal: bool


@dataclass
class Section:
    """Variables of one train on one section."""
    train: int
    source: str
    target: str
    depart: object
    arrive: object
    lines: dict  # line number -> chosen
    from_track: dict  # station track -> chosen
    to_track: dict


def _train_model(model, scheduler, cfg: RouteConfig, horizon: int):
    """Creates one train's movements; returns (sections, station stays)."""
    graph, tid = scheduler.graph, cfg.train_id
    paths = scheduler.resolve_paths(cfg.stops, tid)
    nodes, calls = [cfg.stops[0]], {0: 0}  # calls: node index -> stop index
    for i, path in enumerate(paths):
        nodes += path[1:]
        calls[len(nodes) - 1] = i + 1
    last = len(nodes) - 1
    detail = [cfg.calls.get(i, {}) for i in range(len(cfg.stops))]
    dwell = [d.get("dwell", scheduler.dwell) for d in detail]
    run_time = scheduler._run_times(tid)

    depart = [model.NewIntVar(cfg.start_delay, horizon, f"d{tid}_{i}") for i in range(last)]
    arrive = [model.NewIntVar(cfg.start_delay, horizon, f"a{tid}_{i}") for i in range(last)]
    stopped = [True]
    for i in range(1, last):
        if i in calls:
            stopped.append(True)
            model.Add(depart[i] >= arrive[i - 1] + dwell[calls[i]])
            continue
        stop = model.NewBoolVar(f"stop{tid}_{i}")
        model.Add(depart[i] == arrive[i - 1]).OnlyEnforceIf(stop.Not())
        model.Add(depart[i] >= arrive[i - 1] + 1).OnlyEnforceIf(stop)
        if nodes[i] in graph.junctions:
            model.Add(stop == 0)
        stopped.append(stop)
    stopped.append(True)
    for i, stop_index in calls.items():
        if i < last:
            model.Add(depart[i] >= detail[stop_index].get("depart", 0))

    for i in range(last):  # Run time depends on whether each end is taken from rest
        for start in (False, True):
            for end in (False, True):
                if (stopped[i] is True and not start) or (stopped[i + 1] is True and not end):
                    continue
                when = [] if stopped[i] is True else [stopped[i] if start else stopped[i].Not()]
                when += [] if stopped[i + 1] is True else [stopped[i + 1] if end else stopped[i + 1].Not()]
                seconds = run_time(nodes[i], nodes[i + 1], start, end)
                constraint = model.Add(arrive[i] - depart[i] == seconds)
                if when:
                    constraint.OnlyEnforceIf(when)

    stays, tracks = [], []
    for i, node in enumerate(nodes):
        if i == 0:
            begin, end = depart[0] - dwell[0], depart[0]
        elif i == last:
            begin, end = arrive[-1], arrive[-1] + max(1, dwell[-1])
        else:
            begin = arrive[i - 1]
            end = model.NewIntVar(0, horizon + 1, f"leave{tid}_{i}")
            model.AddMaxEquality(end, [depart[i], begin + 1])
        usable = {
            index: model.NewBoolVar(f"t{tid}_{i}_{index}")
            for index, (kind, length) in enumerate(graph.station_tracks(node, scheduler.default_platforms))
            if cfg.length_m <= length and not (i in calls and kind == "siding")
        }
        model.AddExactlyOne(usable.values())
        tracks.append(usable)
        stays.append((node, begin, end, usable))

    sections = []
    for i in range(last):
        lines = {ln: model.NewBoolVar(f"l{tid}_{i}_{ln}") for ln in graph.lines_for(nodes[i], nodes[i + 1])}
        model.AddExactlyOne(lines.values())
        sections.append(Section(tid, nodes[i], nodes[i + 1], depart[i], arrive[i],
                                lines, tracks[i], tracks[i + 1]))
    return sections, stays


def _connections(model, trains, plans) -> None:
    """A connecting train leaves after its feeder has arrived."""
    for tid, cfg in trains.items():
        for link in cfg.connections:
            departure = next((s for s in plans[tid] if s.source == link["station"]), None)
            feeder = next((s for s in plans.get(link["from_train"], [])
                           if s.target == link["station"]), None)
            if departure is None:
                continue
            if feeder is None:
                raise ValueError(f"Train #{tid} connects with a train that never reaches {link['station']}.")
            model.Add(departure.depart >= feeder.arrive + link.get("min_transfer", 0))


def _hint(model, plans, events) -> None:
    """Starts the search from the baseline plan."""
    for tid, sections in plans.items():
        own = [e for e in events if e.train_id == tid]
        for section, event in zip(sections, own):
            model.AddHint(section.depart, event.start_time)
            model.AddHint(section.arrive, event.end_time)
            for line, chosen in section.lines.items():
                model.AddHint(chosen, line == event.line)


def solve_exact(
    graph: RailwayGraph,
    trains: Dict[int, RouteConfig],
    cfg: ConfigManager,
    seconds: float = 30.0,
    workers: int = 8
) -> ExactResult:
    """
    Plans one trip of every train with CP-SAT.

    Raises:
        ValueError: If the baseline cannot plan a train, so there is nothing to compare.
        RuntimeError: If the solver finds no plan, or one the validator rejects.
    """
    once = {tid: dataclasses.replace(t, repeat="once") for tid, t in trains.items()}
    engine = SimulationEngine(graph, cfg)
    engine.set_algorithm("FIRST_FIT")
    baseline: List[ScheduleEvent] = []
    engine.start(once, {}, baseline)
    if engine.unroutable_trains or not baseline:
        raise ValueError(f"First-fit cannot plan trains {sorted(engine.unroutable_trains)}.")
    scheduler = engine.scheduler
    headway = math.ceil(scheduler.table.safety_margin)

    model = cp_model.CpModel()
    horizon = 2 * max(e.end_time for e in baseline) + 86400
    plans, stays = {}, []
    for tid, train in once.items():
        plans[tid], own = _train_model(model, scheduler, train, horizon)
        stays += [(tid, *stay) for stay in own]
    add_line_rules(model, graph, [s for plan in plans.values() for s in plan], headway, horizon)
    add_station_rules(model, graph, stays, horizon)
    _connections(model, once, plans)
    model.Minimize(sum(
        int(WEIGHTS.get(t.priority, 1.0)) * (plans[tid][-1].arrive - t.start_delay)
        for tid, t in once.items()
    ))
    _hint(model, plans, baseline)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_workers = workers
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise RuntimeError(f"CP-SAT found no plan: {solver.StatusName(status)}")

    def chosen(options: dict) -> int:
        return next(key for key, var in options.items() if solver.Value(var))

    events = []
    for tid, sections in plans.items():
        for i, s in enumerate(sections):
            events.append(ScheduleEvent(
                tid, s.source, s.target, solver.Value(s.depart), solver.Value(s.arrive),
                once[tid].color, i == 0, i == len(sections) - 1,
                chosen(s.lines), chosen(s.from_track), chosen(s.to_track)
            ))
    events.sort(key=lambda e: (e.start_time, e.train_id))
    report = validate_schedule(
        graph, once, events, scheduler.min_headway, scheduler.dwell, scheduler.default_platforms,
        scheduler.acceleration, scheduler.braking
    )
    if report.violations:
        raise RuntimeError(f"CP-SAT plan failed validation: {report.violations[:3]}")
    return ExactResult(
        events, journey_cost(once, events), journey_cost(once, baseline),
        solver.BestObjectiveBound(), status == cp_model.OPTIMAL
    )
