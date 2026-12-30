"""
Comprehensive Unit, Integration, Stress, and Regression Test Suite for Smart Rail.
"""

from algorithms import (
    ALGORITHM_REGISTRY,
    PATHFINDING_REGISTRY,
    CSPScheduler,
    DynamicRerouteScheduler,
    GreedyScheduler,
    PriorityEDFScheduler,
    bfs_path,
    dfs_path,
    dijkstra_path,
    floyd_warshall_all_pairs,
)
from algorithms.floyd_warshall import reconstruct_floyd_path
from core.config_manager import ConfigManager
from check_schedules import run_and_validate
from core.models import RailwayGraph, RouteConfig, ScheduleEvent
from core.schedule_validator import validate_schedule
from core.scenario_manager import ScenarioManager
from core.simulation_engine import SimulationEngine
from generators.map_generator import generate_random_map, generate_random_trains
from main import App
from ui.ui_widgets import SimulatorUI
import pygame
import pygame_gui


def test_config_manager():
    cfg = ConfigManager("data/config.json")
    assert cfg.get("window", "width") == 1280
    assert len(cfg.get_color("bg")) == 3
    assert len(cfg.get_preset_train_colors()) > 0
    print("[PASS] test_config_manager")


def test_scenario_manager_and_json_save():
    sm = ScenarioManager("data/maps")
    scenarios = sm.scan_scenarios()
    assert "EGYPT" in scenarios
    assert "HUB" in scenarios
    assert "LONDON" in scenarios
    assert "EMPTY" in scenarios

    g, trains, _ = sm.load_scenario("EGYPT")
    assert len(g.cached_pos) == 15
    assert len(trains) == 5

    # Test saving custom scenario
    g_custom = RailwayGraph()
    g_custom.add_station("TestAlpha", 100, 200)
    g_custom.add_station("TestBeta", 300, 400)
    g_custom.add_track("TestAlpha", "TestBeta")
    t_custom = {99: RouteConfig(99, ["TestAlpha", "TestBeta"], (255, 0, 0), 0, 1)}

    ok, msg = sm.save_scenario("autotest_map", g_custom, t_custom)
    assert ok is True
    assert "AUTOTEST_MAP" in sm.scan_scenarios()

    g_loaded, t_loaded, _ = sm.load_scenario("AUTOTEST_MAP")
    assert len(g_loaded.cached_pos) == 2
    assert len(t_loaded) == 1
    print("[PASS] test_scenario_manager_and_json_save")


def test_pathfinding_algorithms():
    g = RailwayGraph()
    g.add_station("A", 0, 0)
    g.add_station("B", 100, 0)
    g.add_station("C", 200, 0)
    g.add_station("D", 300, 0)
    g.add_track("A", "B")
    g.add_track("B", "C")
    g.add_track("C", "D")
    g.add_track("A", "D")  # Long direct bypass

    p_bfs = bfs_path(g, "A", "D")
    assert p_bfs == ["A", "D"]

    p_dfs = dfs_path(g, "A", "D")
    assert len(p_dfs) >= 2
    assert p_dfs[0] == "A" and p_dfs[-1] == "D"

    p_dijkstra = dijkstra_path(g, "A", "C")
    assert p_dijkstra == ["A", "B", "C"]

    dist_mat, next_mat = floyd_warshall_all_pairs(g)
    assert dist_mat[("A", "B")] == 3600  # 100 km at 100 km/h
    p_floyd = reconstruct_floyd_path(next_mat, "A", "C")
    assert p_floyd == ["A", "B", "C"]
    print("[PASS] test_pathfinding_algorithms (BFS, DFS, Dijkstra, Floyd-Warshall)")


def test_deconfliction_schedulers():
    g = RailwayGraph()
    g.add_station("Node1", 0, 0)
    g.add_station("Node2", 100, 0)
    g.add_track("Node1", "Node2")

    schedulers = [
        ("GREEDY", GreedyScheduler(g, safety_margin=10.0)),
        ("CSP", CSPScheduler(g, safety_margin=10.0)),
        ("PRIORITY_EDF", PriorityEDFScheduler(g, safety_margin=10.0)),
        ("DYNAMIC_REROUTE", DynamicRerouteScheduler(g, safety_margin=10.0)),
    ]

    for name, s in schedulers:
        s.reset()
        e1, c1, _ = s.schedule_route(1, ["Node1", "Node2"], (255, 0, 0), 0, priority=1)
        assert len(e1) == 1
        t1_end = e1[0].end_time

        e2, c2, _ = s.schedule_route(2, ["Node2", "Node1"], (0, 255, 0), 0, priority=2)
        assert len(e2) == 1
        t2_start = e2[0].start_time

        assert t2_start >= t1_end, f"[{name}] Head-on collision prevented: T1 ends at {t1_end}, T2 starts at {t2_start}"
        assert c2 > 0, f"[{name}] Conflicts were avoided"

    print("[PASS] test_deconfliction_schedulers (GREEDY, CSP, PRIORITY_EDF, DYNAMIC_REROUTE)")


def test_random_map_generator():
    g_rand, trains_rand = generate_random_map(num_stations=8)
    assert len(g_rand.cached_pos) == 8
    assert len(g_rand.get_all_edges()) >= 7
    assert len(trains_rand) >= 4
    for t in trains_rand.values():
        assert len(t.stops) >= 2
        assert t.priority in (1, 2, 3)
    print("[PASS] test_random_map_generator")


def test_simulation_engine_lifecycle():
    cfg = ConfigManager("data/config.json")
    sm = ScenarioManager("data/maps")
    g, trains, _ = sm.load_scenario("HUB")

    engine = SimulationEngine(g, cfg)
    agents = {}
    planned = []

    assert engine.start(trains, agents, planned) is True
    assert len(agents) == len(trains)
    assert len(planned) > 0

    for _ in range(100):
        engine.update_tick(agents, trains)

    assert engine.sim_time == 100
    engine.reset(agents, planned)
    assert engine.mode == "EDITOR"
    assert len(agents) == 0
    print("[PASS] test_simulation_engine_lifecycle")


def test_responsive_ui_metrics():
    cfg = ConfigManager("data/config.json")
    pygame.init()
    resolutions = [(800, 600), (1024, 768), (1280, 720), (1600, 900), (1920, 1080), (2560, 1440)]

    for w, h in resolutions:
        pygame.display.set_mode((w, h))
        mgr = pygame_gui.UIManager((w, h))
        ui = SimulatorUI(mgr, cfg, w, h)
        panel_x, panel_w, content_w, tab_w = ui.get_layout_metrics()

        assert panel_w >= 320 and panel_w <= 420
        assert panel_x == w - panel_w
        assert content_w == panel_w - 30
        assert tab_w > 0
    pygame.quit()
    print("[PASS] test_responsive_ui_metrics (6 arbitrary screen aspect ratios)")


def test_multi_algorithm_stress_matrix():
    cfg = ConfigManager("data/config.json")
    sm = ScenarioManager("data/maps")
    scenarios = ["EGYPT", "HUB", "LONDON"]
    algorithms = ["CSP", "GREEDY", "PRIORITY_EDF", "DYNAMIC_REROUTE"]

    for sc in scenarios:
        g, trains, _ = sm.load_scenario(sc)
        for algo in algorithms:
            engine = SimulationEngine(g, cfg)
            engine.set_algorithm(algo)
            agents = {}
            planned = []

            ok = engine.start(trains, agents, planned)
            assert ok is True, f"Failed starting {sc} with {algo}"

            # Step 100 ticks stress test
            for _ in range(100):
                engine.update_tick(agents, trains)

            assert engine.sim_time == 100
            engine.reset(agents, planned)
            assert engine.mode == "EDITOR"

    print("[PASS] test_multi_algorithm_stress_matrix (12 scenario-algorithm matrix combinations)")


def assert_continuous(events, stops):
    """Checks that events form one unbroken, time-ordered journey from first stop to last."""
    assert events, "Expected a schedule but got none"
    assert events[0].source == stops[0] and events[-1].target == stops[-1]
    for prev, nxt in zip(events, events[1:]):
        assert prev.target == nxt.source, f"Train jumped from {prev.target} to {nxt.source}"
        assert nxt.start_time >= prev.end_time


def test_congested_track_is_never_skipped():
    g = RailwayGraph()
    for i, name in enumerate("ABC"):
        g.add_station(name, i * 500, 0)
    g.add_track("A", "B")
    g.add_track("B", "C")

    for name, solver_cls in ALGORITHM_REGISTRY.items():
        s = solver_cls(g, safety_margin=180.0)
        for tid in range(60):  # Books A-B solid for longer than the old search limits
            s.schedule_route(tid, ["A", "B"], (0, 0, 0), 0)
        events, _, _ = s.schedule_route(99, ["A", "C"], (0, 0, 0), 0)
        assert [(e.source, e.target) for e in events] == [("A", "B"), ("B", "C")], name
        assert_continuous(events, ["A", "C"])
    print("[PASS] test_congested_track_is_never_skipped")


def test_unreachable_stop_rejects_whole_route():
    g = RailwayGraph()
    for i, name in enumerate("ABCD"):
        g.add_station(name, i * 100, 0)
    g.add_track("A", "B")
    g.add_track("C", "D")

    for name, solver_cls in ALGORITHM_REGISTRY.items():
        s = solver_cls(g, safety_margin=180.0)
        events, _, _ = s.schedule_route(1, ["A", "B", "C", "D"], (0, 0, 0), 0)
        assert events == [], f"[{name}] Scheduled a route with a missing link"
        assert not s.table.reservations, f"[{name}] Rejected route left track reserved"

        engine = SimulationEngine(g, ConfigManager("data/config.json"))
        engine.set_algorithm(name)
        agents = {}
        trains = {
            1: RouteConfig(1, ["A", "B", "C", "D"], (0, 0, 0)),
            2: RouteConfig(2, ["A", "B"], (0, 0, 0)),
        }
        engine.start(trains, agents, [])
        ops = engine.scheduling_ops
        for _ in range(20):
            engine.update_tick(agents, trains)
        assert engine.unroutable_trains == {1}
        assert engine.scheduling_ops == ops, "Unroutable train was replanned every tick"
        assert agents[1].visual_pos == g.get_pos("A")
    print("[PASS] test_unreachable_stop_rejects_whole_route")


def test_priority_edf_plans_express_first():
    g = RailwayGraph()
    g.add_station("A", 0, 0)
    g.add_station("B", 500, 0)
    g.add_track("A", "B")
    trains = {  # Deliberately listed lowest priority first
        1: RouteConfig(1, ["A", "B"], (0, 0, 0), 0, 3),
        2: RouteConfig(2, ["A", "B"], (0, 0, 0), 0, 2),
        3: RouteConfig(3, ["A", "B"], (0, 0, 0), 0, 1),
    }

    def first_departures(algo):
        engine = SimulationEngine(g, ConfigManager("data/config.json"))
        engine.set_algorithm(algo)
        agents = {}
        engine.start(trains, agents, [])
        assert list(agents) == [1, 2, 3], "Planning order must not reorder the train list"
        return {tid: a.schedule_queue[0].start_time for tid, a in agents.items()}

    edf = first_departures("PRIORITY_EDF")
    assert edf[3] == 0
    assert edf[3] < edf[2] < edf[1], edf

    # The other solvers stay first-come-first-served baselines
    assert first_departures("CSP")[1] == 0
    print("[PASS] test_priority_edf_plans_express_first")


def test_route_text_with_spaces_in_names():
    g = RailwayGraph()
    for i, name in enumerate(["Cairo", "Port Said", "Port", "Beni Suef"]):
        g.add_station(name, i * 100, 0)

    assert g.parse_route("Port Said, Cairo, Beni Suef") == (["Port Said", "Cairo", "Beni Suef"], [])
    assert g.parse_route("Port Said Cairo Beni Suef") == (["Port Said", "Cairo", "Beni Suef"], [])
    assert g.parse_route("Port, Cairo,") == (["Port", "Cairo"], [])
    assert g.parse_route("Cairo, Atlantis, Port Said") == (["Cairo", "Port Said"], ["Atlantis"])
    assert g.parse_route("  ") == ([], [])
    print("[PASS] test_route_text_with_spaces_in_names")


def test_train_form_keeps_spaced_stations():
    app = App()
    original = list(app.train_route_configs[103].stops)
    assert "Port Said" in original

    # Select train 103 in the list, then save it unchanged
    app.active_tab = "SCHEDULES"
    app.train_list_rects = [(pygame.Rect(0, 0, 10, 10), 103)]
    click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(5, 5), button=1)
    app._handle_mouse_down(click, 360)
    app.add_custom_train()
    assert app.train_route_configs[103].stops == original

    # Append a stop from the dropdown
    pygame.event.clear()
    pygame.event.post(pygame.event.Event(
        pygame_gui.UI_DROP_DOWN_MENU_CHANGED, ui_element=app.ui.drop_stops, text="Beni Suef"))
    app.handle_events()
    app.add_custom_train()
    assert app.train_route_configs[103].stops == original + ["Beni Suef"]

    # A typo is reported and leaves the saved train alone
    app.ui.input_troute.set_text("Cairo, Atlantis, Suez")
    app.add_custom_train()
    assert "Atlantis" in app.feedback_message
    assert app.train_route_configs[103].stops == original + ["Beni Suef"]
    pygame.quit()
    print("[PASS] test_train_form_keeps_spaced_stations")


def test_validator_catches_broken_schedules():
    g = RailwayGraph()
    for i, name in enumerate("ABC"):
        g.add_station(name, i * 100, 0)
    g.add_track("A", "B")
    g.add_track("B", "C")
    trains = {1: RouteConfig(1, ["A", "B", "C"], (0, 0, 0))}

    def check(events, manifests=trains):
        return validate_schedule(g, manifests, events, min_headway=180, dwell=120).violations

    def evt(tid, a, b, start, end):
        return ScheduleEvent(tid, a, b, start, end)

    good = [evt(1, "A", "B", 0, 3600), evt(1, "B", "C", 3720, 7320)]
    assert check(good) == []
    assert any("no schedule" in v for v in check([]))
    assert any("never reaches C" in v for v in check(good[:1]))
    assert any("trip does not start" in v for v in check(good[1:]))
    assert any("departs before 3720" in v for v in check([good[0], evt(1, "B", "C", 3601, 7201)]))
    assert any("faster than" in v for v in check([good[0], evt(1, "B", "C", 3720, 4000)]))
    assert any("no such track" in v for v in check([evt(1, "A", "C", 0, 7200)]))
    assert any("jumped from B" in v for v in check([good[0], evt(1, "A", "B", 7320, 10920)]))

    two = {**trains, 2: RouteConfig(2, ["C", "B"], (0, 0, 0))}
    assert any("too close" in v for v in check(good + [evt(2, "C", "B", 7499, 11099)], two))
    assert check(good + [evt(2, "C", "B", 7500, 11100)], two) == []
    print("[PASS] test_validator_catches_broken_schedules")


def test_all_schedulers_pass_validation():
    cfg = ConfigManager("data/config.json")
    sm = ScenarioManager("data/maps")
    for scenario in ["EGYPT", "HUB", "LONDON"]:
        g, trains, _ = sm.load_scenario(scenario)
        for algo in ALGORITHM_REGISTRY:
            report = run_and_validate(g, trains, algo, cfg, days=3)
            assert report.ok, f"{scenario}/{algo}: {report.violations[:3]}"
    print("[PASS] test_all_schedulers_pass_validation")


if __name__ == "__main__":
    test_config_manager()
    test_scenario_manager_and_json_save()
    test_pathfinding_algorithms()
    test_deconfliction_schedulers()
    test_random_map_generator()
    test_simulation_engine_lifecycle()
    test_responsive_ui_metrics()
    test_multi_algorithm_stress_matrix()
    test_congested_track_is_never_skipped()
    test_unreachable_stop_rejects_whole_route()
    test_priority_edf_plans_express_first()
    test_route_text_with_spaces_in_names()
    test_train_form_keeps_spaced_stations()
    test_validator_catches_broken_schedules()
    test_all_schedulers_pass_validation()
    print("=======================================================")
    print("ALL 15 COMPREHENSIVE TEST SUITES PASSED (100%)")
    print("=======================================================")
