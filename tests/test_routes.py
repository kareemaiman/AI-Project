"""Tests for offering the planner more than the quickest route."""

from analysis import variables
from analysis.planner import Search
from analysis.routes import alternatives, path_time
from core.scenario_manager import ScenarioManager


def london():
    return ScenarioManager("data/maps").load_scenario("LONDON")[0]


def test_alternatives_are_quickest_first_and_limited():
    graph = london().graph
    nodes = list(graph.nodes)
    found = alternatives(graph, nodes[0], nodes[-1], 5, 3.0)
    times = [path_time(graph, p) for p in found]
    assert times == sorted(times) and len({tuple(p) for p in found}) == len(found)
    assert all(t <= 3 * times[0] and len(set(p)) == len(p) for p, t in zip(found, times))
    assert len(alternatives(graph, nodes[0], nodes[-1], 5, 1.0)) <= len(found)
    assert alternatives(graph, nodes[0], nodes[-1], 1, 1.0) == found[:1]


def test_planner_is_offered_detours_only_where_they_exist(cfg, line):
    graph = london()
    variables.set_value(cfg, "planner", "route_choices", 1)
    quickest = Search(graph, cfg).candidates
    variables.set_value(cfg, "planner", "route_choices", 5)
    wider = Search(graph, cfg).candidates
    assert set(quickest) < set(wider)
    assert len({min(c, c[::-1]) for c in wider}) == len(wider), "No route twice"
    straight = line("ABCD")
    assert len(Search(straight, cfg).candidates) == 6
