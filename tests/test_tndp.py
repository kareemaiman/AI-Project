"""Tests for the benchmark version of the planning problem, on a made-up network."""

import pytest

from analysis.tndp import RouteSearch, evaluate, instance, load, read_matrix, route_pool, solve
from tools import mandl


def toy():
    """A square 0-1-2-3 with a slow diagonal between 0 and 2."""
    times = [[0, 60, 500, 60], [60, 0, 60, 0], [500, 60, 0, 60], [60, 0, 60, 0]]
    trips = [[0, 10, 10, 10], [10, 0, 10, 10], [10, 10, 0, 10], [10, 10, 10, 0]]
    return instance(times, trips)


def test_route_pool_respects_the_rules():
    streets = toy().streets
    assert streets.number_of_edges() == 5
    quickest, every = route_pool(streets, True, 2, 3), route_pool(streets, False, 2, 3)
    assert len(quickest) == 6 < len(every)
    assert all(2 <= len(route) <= 3 for route in every)


def test_published_measures():
    data = toy()
    one = evaluate(data, [("0", "1", "2", "3")])
    assert one.direct == pytest.approx(100) and one.unserved == 0 and one.total_route == 180
    assert one.journey == pytest.approx(100)  # Ten hops of a minute over six pairs
    split = evaluate(data, [("0", "1", "2"), ("2", "3")])
    assert split.one == pytest.approx(100 / 3) and split.direct == pytest.approx(200 / 3)
    assert split.journey > one.journey
    assert evaluate(data, [("0", "1")]).unserved == pytest.approx(100 * 5 / 6)


def test_search_agrees_with_the_evaluator(cfg):
    data = toy()
    search = RouteSearch(data, cfg, seed=1, shortest_only=False)
    routes = solve(data, cfg, 2, 1, 1, False)
    lines = tuple(type("L", (), {"stops": r, "trains": 1})() for r in routes)
    assert search.cost(lines) == pytest.approx(evaluate(data, routes).journey)
    assert search.timing.overload([]) == 0
    assert solve(data, cfg, 2, 1, 1, True, "local")


def write(folder, name, rows):
    (folder / name).write_text("\r\n\r\n".join(" ".join(str(x) for x in row) for row in rows))


def test_files_and_command(tmp_path, capsys):
    write(tmp_path, "MandlTravelTimes.txt", [[0, 1, "Inf"], [1, 0, 2], ["Inf", 2, 0]])
    write(tmp_path, "MandlDemand.txt", [[0, 5, 5], [5, 0, 5], [5, 5, 0]])
    data = load(tmp_path)
    assert data.streets.number_of_edges() == 2 and data.streets.edges["1", "2"]["weight"] == 120
    args = ["--data", str(tmp_path), "--routes", "1", "--seconds", "0.3", "--seeds", "1",
            "--methods", "local", "--workers"]
    for workers in ("1", "2"):
        assert mandl.main([*args, workers]) == 0
    assert "Best route set: 1-2-3" in capsys.readouterr().out
    write(tmp_path, "MandlDemand.txt", [[0, 5], [5, 0]])
    assert mandl.main([*args, "1"]) == 1
    with pytest.raises(ValueError):
        load(tmp_path)
    write(tmp_path, "MandlDemand.txt", [[0, 5]])
    with pytest.raises(ValueError):
        read_matrix(tmp_path / "MandlDemand.txt")
