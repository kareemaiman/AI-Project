"""
Station platform capacity and deadlock tests.
"""

import tempfile
from algorithms import ALGORITHM_REGISTRY
from core.config_manager import ConfigManager
from core.simulation_engine import SimulationEngine
from core.models import RailwayGraph, RouteConfig
from core.scenario_manager import ScenarioManager
from core.schedule_validator import validate_schedule


def line(names, platforms):
    """Builds a straight single-track line with the given platform counts."""
    g = RailwayGraph()
    for i, (name, count) in enumerate(zip(names, platforms)):
        g.add_station(name, i * 200, 0, count)
    for a, b in zip(names, names[1:]):
        g.add_track(a, b)
    return g


def plan(g, solver_cls, routes):
    """Books every route in turn and returns the events plus the validation report."""
    solver = solver_cls(g, safety_margin=180.0)
    trains, events = {}, []
    for tid, stops in enumerate(routes, 1):
        trains[tid] = RouteConfig(tid, stops, (0, 0, 0))
        booked, _, _ = solver.schedule_route(tid, stops, (0, 0, 0), 0)
        assert booked, f"{solver_cls.__name__} could not place train {tid}"
        events += booked
    report = validate_schedule(g, trains, events, solver.min_headway, solver.dwell)
    assert report.ok, f"{solver_cls.__name__}: {report.violations[:3]}"
    return events, report


def test_opposing_trains_on_single_platform_line():
    g = line("ABCDE", [1, 1, 1, 1, 1])
    routes = [list("ABCDE"), list("EDCBA")] * 4
    for solver_cls in ALGORITHM_REGISTRY.values():
        _, report = plan(g, solver_cls, routes)
        assert report.peak_station_occupancy == 1
    print("[PASS] test_opposing_trains_on_single_platform_line")


def test_second_platform_lets_a_train_wait_midway():
    def last_arrivals(platforms, solver_cls):
        g = RailwayGraph()
        # Long section A-B, short section B-C: the second train can reach B and wait there
        for name, x in [("A", 0), ("B", 1000), ("C", 1100)]:
            g.add_station(name, x, 0, platforms)
        g.add_track("A", "B")
        g.add_track("B", "C")
        events, _ = plan(g, solver_cls, [["A", "C"], ["C", "A"]])
        return max(e.end_time for e in events)

    for solver_cls in ALGORITHM_REGISTRY.values():
        assert last_arrivals(2, solver_cls) < last_arrivals(1, solver_cls)
    print("[PASS] test_second_platform_lets_a_train_wait_midway")


def test_validator_reports_overfull_station():
    g = line("ABC", [1, 1, 1])
    solver = ALGORITHM_REGISTRY["FIRST_FIT"](g)
    solver.default_platforms = 9
    g.platforms.clear()
    trains = {t: RouteConfig(t, stops, (0, 0, 0)) for t, stops in
              [(1, ["A", "B"]), (2, ["C", "B"])]}
    events = []
    for tid, cfg in trains.items():
        events += solver.schedule_route(tid, cfg.stops, cfg.color, 0)[0]
    g.platforms["B"] = 1
    report = validate_schedule(g, trains, events, 180, 120)
    assert any("B has no track 1" in v for v in report.violations), report.violations
    print("[PASS] test_validator_reports_overfull_station")


def test_platforms_survive_save_and_load():
    sm = ScenarioManager(tempfile.mkdtemp())
    g = line("AB", [4, None])
    ok, _ = sm.save_scenario("platform_roundtrip", g, {})
    assert ok
    try:
        loaded, _, _ = sm.load_scenario("PLATFORM_ROUNDTRIP")
        assert loaded.platforms == {"A": 4}
        assert ConfigManager("data/config.json").get("simulation", "default_platforms") == 2
    finally:
        (sm.maps_dir / "platform_roundtrip.json").unlink()
    print("[PASS] test_platforms_survive_save_and_load")


def test_drawn_trains_never_exceed_platforms():
    cfg = ConfigManager("data/config.json")
    sm = ScenarioManager("data/maps")
    for scenario in ["EGYPT", "HUB", "LONDON"]:
        g, trains, _ = sm.load_scenario(scenario)
        for algo in ALGORITHM_REGISTRY:
            engine = SimulationEngine(g, cfg)
            engine.set_algorithm(algo)
            agents = {}
            engine.start(trains, agents, [])
            for tid, agent in agents.items():
                if trains[tid].start_delay > engine.scheduler.dwell:
                    assert not agent.on_network, "Drawn before its start delay"

            hidden = 0
            for _ in range(2000):
                engine.update_tick(agents, trains, 60)
                standing = {}
                for agent in agents.values():
                    hidden += not agent.on_network
                    for name, pos in g.cached_pos.items():
                        # A train leaving on this very tick has already given up its platform
                        leaving = agent.current_event and agent.current_event.start_time == engine.sim_time
                        if agent.on_network and not leaving and agent.visual_pos == pos:
                            standing[name] = standing.get(name, 0) + 1
                for name, count in standing.items():
                    limit = len(g.station_tracks(name, engine.scheduler.default_platforms))
                    assert count <= limit, f"{scenario}/{algo}: {count} drawn at {name} at {engine.sim_time}"
            assert hidden, "Off-network trains were never hidden"
    print("[PASS] test_drawn_trains_never_exceed_platforms")


def test_run_time_uses_length_and_speed_limits():
    g = line("ABC", [2, 2, 2])  # 200 km per section at the 100 km/h default
    assert g.graph.edges["A", "B"]["weight"] == 7200
    g.add_track("A", "B", length_km=50, speed_kmh=200)
    assert g.graph.edges["A", "B"]["weight"] == 900
    assert g.run_time("A", "B", max_speed_kmh=80) == 2250
    assert g.run_time("A", "B", max_speed_kmh=300) == 900, "A fast train cannot beat the track"

    for solver_cls in ALGORITHM_REGISTRY.values():
        solver = solver_cls(g)
        solver.profiles[1] = RouteConfig(1, ["A", "C"], (0, 0, 0), max_speed_kmh=80)
        events, _, _ = solver.schedule_route(1, ["A", "C"], (0, 0, 0), 0)
        assert [e.end_time - e.start_time for e in events] == [2273, 9023], solver_cls.__name__  # +22 s each to start and stop
    print("[PASS] test_run_time_uses_length_and_speed_limits")


def test_train_stops_or_passes_through():
    g = line("ABC", [2, 2, 2])
    for solver_cls in ALGORITHM_REGISTRY.values():
        # Passing B costs nothing; stopping there costs braking, dwell and restarting
        through, _, _ = solver_cls(g).schedule_route(1, ["A", "C"], (0, 0, 0), 0)
        assert [e.end_time - e.start_time for e in through] == [7228, 7228]
        assert through[1].start_time == through[0].end_time

        calling, _, _ = solver_cls(g).schedule_route(1, ["A", "B", "C"], (0, 0, 0), 0)
        assert [e.end_time - e.start_time for e in calling] == [7256, 7256]
        assert calling[1].start_time == calling[0].end_time + 120
    assert g.run_time("A", "B", 100, 0.5, 0.5) == 7256
    g.add_track("A", "B", length_km=0.5)
    assert g.run_time("A", "B", 100, 0.5, 0.5) == 64  # Too short to reach full speed
    print("[PASS] test_train_stops_or_passes_through")


def test_route_choice_uses_train_speed():
    g = RailwayGraph()
    for name, x, y in [("A", 0, 0), ("B", 100, 0), ("C", 200, 0), ("D", 100, 50)]:
        g.add_station(name, x, y)
    for u, v, km in [("A", "B", 100), ("B", "C", 100)]:
        g.add_track(u, v, length_km=km, speed_kmh=250)  # Longer but fast
    for u, v, km in [("A", "D", 70), ("D", "C", 70)]:
        g.add_track(u, v, length_km=km, speed_kmh=100)  # Shorter but slow

    for solver_cls in ALGORITHM_REGISTRY.values():
        for top, via in [(None, "B"), (80, "D")]:
            solver = solver_cls(g)
            solver.profiles[1] = RouteConfig(1, ["A", "C"], (0, 0, 0), max_speed_kmh=top)
            events, _, _ = solver.schedule_route(1, ["A", "C"], (0, 0, 0), 0)
            assert events[0].target == via, f"{solver_cls.__name__} with top speed {top}"
    print("[PASS] test_route_choice_uses_train_speed")


def test_real_units_survive_save_and_load():
    sm = ScenarioManager(tempfile.mkdtemp())
    g = line("ABC", [2, 2, 2])
    g.km_per_unit = 1.5
    g.add_track("A", "B", length_km=12.5, speed_kmh=60)
    g.add_track("B", "C")
    trains = {1: RouteConfig(1, ["A", "C"], (0, 0, 0), 1200, 2, 90.0)}
    assert sm.save_scenario("units_roundtrip", g, trains)[0]
    try:
        loaded, loaded_trains, _ = sm.load_scenario("UNITS_ROUNDTRIP")
        assert loaded.km_per_unit == 1.5
        assert loaded.graph.edges["A", "B"]["weight"] == 750
        assert loaded.graph.edges["B", "C"]["length_km"] == 300
        assert (loaded_trains[1].start_delay, loaded_trains[1].max_speed_kmh) == (1200, 90.0)
    finally:
        (sm.maps_dir / "units_roundtrip.json").unlink()
    print("[PASS] test_real_units_survive_save_and_load")

