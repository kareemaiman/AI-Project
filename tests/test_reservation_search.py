"""Tests for algorithms/reservation.py and algorithms/route_search.py."""

import math

from algorithms.first_fit import FirstFitScheduler
from algorithms.reservation import ReservationTable
from algorithms.route_search import Call, Move, search_journey, split_into_hops, time_to_go
from core.models import RouteConfig


def test_reserve_and_conflict():
    table = ReservationTable(10)
    assert table.get_edge_key("B", "A", 1) == ("A", "B", 1)
    table.reserve("A", "B", 100, 200, 1)
    assert table.check_conflict("A", "B", 150, 160) and table.check_conflict("B", "A", 205, 300)
    assert not table.check_conflict("B", "A", 210, 300) and not table.check_conflict("A", "B", 0, 90)
    assert not table.check_conflict("A", "B", 150, 160, line=1)
    assert table.earliest_clear("B", "A", 0, 100) == 210


def test_following_with_signal_blocks():
    table = ReservationTable(10)
    table.reserve("A", "B", 0, 400, 1)
    assert table.earliest_clear("A", "B", 0, 400, blocks=4) == 110  # One block plus headway
    assert table.earliest_clear("A", "B", 0, 400, blocks=1) == 410
    assert table.earliest_clear("B", "A", 0, 400, blocks=4) == 410  # Opposing: whole section


def test_station_windows_closures_cleanup_and_reset():
    table = ReservationTable(10)
    table.occupy("S", 100, 200)
    assert table.free_windows("S") == [(-math.inf, 100), (200, math.inf)]
    assert table.free_windows("S", 1) == [(-math.inf, math.inf)]
    table.close("S", 300, 400)
    assert table.free_windows("S") == [(-math.inf, 100), (200, 300), (400, math.inf)]
    table.close(frozenset("AB"), 0, 50)
    assert table.earliest_clear("A", "B", 0, 10) == 50
    table.reserve("A", "B", 0, 20, 1)
    table.cleanup_old(10_000)
    assert not table.reservations and not table.stays
    table.reset()
    assert not table.closed


def test_split_into_hops_and_time_to_go():
    assert split_into_hops(["A", "J", "B", "C"], {"J"}) == [("A", "J", "B"), ("B", "C")]
    links = [{"A": {("A", "B")}}, {"B": {("B", "C")}}]
    tables = time_to_go(links, ["B", "C"], [Call(0, 0), Call(30, 0), Call(30, 0)], lambda hop: 100)
    assert tables[1] == {"C": 0, "B": 100}
    assert tables[0] == {"B": 130, "A": 230}


def test_search_journey_direct(line):
    g = line("AB")
    moves, conflicts = search_journey(
        ReservationTable(180), g, [[["A", "B"]]], 500, 60, 180,
        [Call(120, 0), Call(120, 0)], 0, 2, lambda u, v, a, b: 1000
    )
    assert moves == [Move("A", "B", 500, 1500, 0, 0, 0)] and conflicts == 0


def test_search_respects_booked_departure_and_rejects_junction_call(line):
    g = line("AB")
    args = (ReservationTable(180), g, [[["A", "B"]]], 0, 60, 180)
    moves, _ = search_journey(*args, [Call(120, 900), Call(120, 0)], 0, 2, lambda *a: 100)
    assert moves[0].depart == 900
    g.junctions.add("B")
    assert search_journey(*args, [Call(120, 0)] * 2, 0, 2, lambda *a: 100) == ([], 0)


def test_junction_is_passed_without_waiting(line):
    g = line("AJB")
    g.junctions.add("J")
    solver = FirstFitScheduler(g)
    solver.table.reserve("J", "B", 0, 9000, 99)  # Far side busy: must wait at A, not at J
    events, _, _ = solver.schedule_route(1, ["A", "B"], (0, 0, 0), 0)
    assert events[1].start_time == events[0].end_time
    assert events[0].start_time > 0


def test_train_length_and_sidings(line):
    g = line("ABC")
    g.platform_lengths["B"] = [100.0]
    g.sidings["B"] = [500.0]
    solver = FirstFitScheduler(g)
    solver.profiles[1] = RouteConfig(1, ["A", "B"], (0, 0, 0), length_m=200)
    assert solver.schedule_route(1, ["A", "B"], (0, 0, 0), 0)[0] == []  # Platform too short, siding is no call
    solver.profiles[2] = RouteConfig(2, ["A", "C"], (0, 0, 0), length_m=200)
    assert solver.schedule_route(2, ["A", "C"], (0, 0, 0), 0)[0]  # May pass through


def test_double_track_lets_opposing_trains_cross(line):
    def last_arrival(tracks):
        solver = FirstFitScheduler(line("AB", tracks=tracks))
        first = solver.schedule_route(1, ["A", "B"], (0, 0, 0), 0)[0]
        second = solver.schedule_route(2, ["B", "A"], (0, 0, 0), 0)[0]
        return max(first[-1].end_time, second[-1].end_time)

    assert last_arrival(2) < last_arrival(1)


def test_closure_delays_the_journey(line):
    g = line("AB")
    g.close_track("A", "B", 0, 5000)
    events, _, _ = FirstFitScheduler(g).schedule_route(1, ["A", "B"], (0, 0, 0), 0)
    assert events[0].start_time >= 5000
