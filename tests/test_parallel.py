"""Tests for running several searches at once."""

from analysis import parallel, variables
from analysis.parallel import one_search, search_all
from core.scenario_manager import ScenarioManager


def egypt():
    return ScenarioManager("data/maps").load_scenario("EGYPT")[0]


def test_side_by_side_keeps_the_best_of_all(cfg):
    graph = egypt()
    variables.set_value(cfg, "planner", "parallel", 2)
    plans, rated = search_all(graph, cfg, 5, 2, seed=1)
    assert 0 < len(plans) <= cfg.get("planner", "finalists") and rated > 0
    assert len({frozenset(p) for p in plans}) == len(plans)


def test_stop_reaches_the_other_processes(cfg):
    variables.set_value(cfg, "planner", "parallel", 2)
    plans, rated = search_all(egypt(), cfg, 5, 300, stop=lambda: True)
    assert rated < 100000  # Returned long before the 300 seconds


def test_one_search_and_worker_setup(cfg):
    class Flag:
        def is_set(self):
            return True

    parallel._start_worker(Flag())
    try:
        best, rated = one_search(egypt(), cfg, 4, 300, 1)
        assert best and rated < 100000
    finally:
        parallel._start_worker(None)
    variables.set_value(cfg, "planner", "parallel", 1)
    assert search_all(egypt(), cfg, 4, 1)[0]
