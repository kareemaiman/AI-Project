"""
Smart Rail CP-SAT Safety Rules.

Line spacing, signalling blocks, closures and station tracks for analysis/cpsat.py. They
restate the rules in core/schedule_validator.py, which checks every solution.
"""

import itertools
from typing import Dict, List


def _ceil_div(model, value, divisor: int, horizon: int, name: str):
    """A variable equal to ceil(value / divisor)."""
    result = model.NewIntVar(0, horizon, name)
    model.AddDivisionEquality(result, value + divisor - 1, divisor)
    return result


def add_line_rules(model, graph, sections: list, headway: int, horizon: int) -> None:
    """Spaces different trains on the same running line and respects closures."""
    by_edge: Dict[frozenset, list] = {}
    for section in sections:
        by_edge.setdefault(frozenset((section.source, section.target)), []).append(section)

    for number, (edge, users) in enumerate(by_edge.items()):
        for kind, key, start, end in graph.closures:
            if kind == "track" and key == edge:
                for s in users:
                    before = model.NewBoolVar("")
                    model.Add(s.arrive <= int(start)).OnlyEnforceIf(before)
                    model.Add(s.depart >= int(end)).OnlyEnforceIf(before.Not())

        blocks = graph.graph.edges[tuple(edge)]["blocks"]
        for i, (x, y) in enumerate(itertools.combinations(users, 2)):
            if x.train == y.train:
                continue
            for line in set(x.lines) & set(y.lines):
                both = [x.lines[line], y.lines[line]]
                first = model.NewBoolVar(f"first{number}_{i}_{line}")
                for lead, follow, flag in ((x, y, first), (y, x, first.Not())):
                    when = both + [flag]
                    if lead.source == follow.source and blocks > 1:
                        ahead = _ceil_div(model, lead.arrive - lead.depart, blocks, horizon, "")
                        mine = _ceil_div(model, follow.arrive - follow.depart, blocks, horizon, "")
                        model.Add(follow.depart >= lead.depart + ahead + headway).OnlyEnforceIf(when)
                        model.Add(follow.arrive >= lead.arrive + mine + headway).OnlyEnforceIf(when)
                    else:
                        model.Add(follow.depart >= lead.arrive + headway).OnlyEnforceIf(when)


def add_station_rules(model, graph, stays: List[tuple], horizon: int) -> None:
    """
    One train at a time on each station track, and none while the station is closed.

    Args:
        stays: (train, station, begin, end, {track: chosen}).
    """
    intervals: Dict[tuple, list] = {}
    for _, station, begin, end, tracks in stays:
        length = model.NewIntVar(0, horizon, "")
        model.Add(length == end - begin)
        for track, chosen in tracks.items():
            intervals.setdefault((station, track), []).append(
                model.NewOptionalIntervalVar(begin, length, end, chosen, "")
            )
    for (station, _), users in intervals.items():
        closed = [
            model.NewIntervalVar(int(start), int(end) - int(start), int(end), "")
            for kind, key, start, end in graph.closures if kind == "station" and key == station
        ]
        model.AddNoOverlap(users + closed)
