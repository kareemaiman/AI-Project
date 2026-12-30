"""
Smart Rail Whole-Journey Space-Time Search.

Finds the earliest arrival for a multi-stop route under line spacing, station track,
train length, booked-departure and closure constraints. The whole journey is found
before anything is booked, so a train never holds a track with nowhere to go.

A train either stops at the end of a hop, spending time braking and later
accelerating, or passes through at speed and must take the next hop at once. A hop
runs from one station to the next, straight through any junctions on the way.
"""

import bisect
import heapq
import itertools
import math
from typing import Callable, Dict, List, NamedTuple, Optional, Tuple


class Move(NamedTuple):
    """One section of a found journey."""
    source: str
    target: str
    depart: int
    arrive: int
    line: int
    from_track: int
    to_track: int


class Call(NamedTuple):
    """Requirements at the origin or at one requested stop."""
    dwell: int
    not_before: int  # Earliest departure (booked time or connection)


def split_into_hops(path: List[str], junctions) -> List[Tuple[str, ...]]:
    """Cuts a station path into station-to-station hops running through junctions."""
    hops: List[Tuple[str, ...]] = []
    current = [path[0]]
    for node in path[1:]:
        current.append(node)
        if node not in junctions:
            hops.append(tuple(current))
            current = [node]
    return hops


def time_to_go(links, goals, calls, hop_cost) -> List[Dict[str, float]]:
    """
    Lower bound, per leg and station, on the seconds still needed to finish.

    It assumes full speed and empty track, so it never overestimates and the search
    can safely explore the most promising stations first.
    """
    tables: List[Dict[str, float]] = [{} for _ in links]
    later = 0.0  # Time for all legs after the one being computed
    for leg in range(len(links) - 1, -1, -1):
        reverse: Dict[str, list] = {}
        for node, hops in links[leg].items():
            for hop in hops:
                reverse.setdefault(hop[-1], []).append((node, hop_cost(hop)))

        distance = {goals[leg]: 0.0}
        queue = [(0.0, goals[leg])]
        while queue:
            d, node = heapq.heappop(queue)
            if d > distance[node]:
                continue
            for previous, cost in reverse.get(node, ()):
                candidate = d + cost
                if candidate < distance.get(previous, math.inf):
                    distance[previous] = candidate
                    heapq.heappush(queue, (candidate, previous))

        tables[leg] = {node: d + later for node, d in distance.items()}
        if leg:
            later = tables[leg].get(goals[leg - 1], 0.0) + calls[leg].dwell
    return tables


def search_journey(
    table,
    graph,
    legs: List[List[List[str]]],
    start_time: int,
    step: int,
    margin: float,
    calls: List[Call],
    train_length: float,
    default_platforms: int,
    run_time: Callable[[str, str, bool, bool], int]
) -> Tuple[List[Move], int]:
    """
    Earliest-arrival A* search over (leg, station, free window on a station track).

    Args:
        table: ReservationTable holding bookings and closures.
        graph: RailwayGraph.
        legs: For each leg, one or more candidate station paths.
        start_time: Earliest departure.
        step: How far apart retry departures are.
        margin: Required headway.
        calls: Origin requirements followed by one entry per leg end.
        train_length: Metres; 0 fits anywhere.
        default_platforms: Platforms at stations that do not set their own.
        run_time: Function (u, v, from_rest, to_rest) returning seconds on a section.

    Returns:
        Tuple[List[Move], int]: (Movements in order, rejected departure attempts)
    """
    links: List[Dict[str, set]] = []
    for paths in legs:
        adjacent: Dict[str, set] = {}
        for path in paths:
            if path[0] in graph.junctions or path[-1] in graph.junctions:
                return [], 0  # A journey cannot call at a junction
            for hop in split_into_hops(path, graph.junctions):
                adjacent.setdefault(hop[0], set()).add(hop)
        links.append(adjacent)
    goals = [paths[0][-1] for paths in legs]
    onward = [{node: sorted(hops) for node, hops in leg.items()} for leg in links]
    origin = legs[0][0][0]

    def grid(t: float) -> int:
        return int(start_time + math.ceil((t - start_time) / step) * step)

    def cruise(hop):
        return sum(run_time(a, b, False, False) for a, b in zip(hop, hop[1:]))

    cache: Dict[tuple, list] = {}  # Bookings do not change while searching

    def tracks_for(station: str, calling: bool, passing: bool):
        """Station tracks a train may use, one per distinct free-time pattern."""
        chosen = cache.get((station, calling, passing))
        if chosen is None:
            distinct = {}
            for index, (kind, length) in enumerate(graph.station_tracks(station, default_platforms)):
                if passing or not (train_length > length or (calling and kind == "siding")):
                    windows = table.free_windows(station, index)
                    distinct.setdefault(tuple(windows), (index, windows, [high for _, high in windows]))
            chosen = cache[(station, calling, passing)] = list(distinct.values())
        return chosen

    def shape(a: str, b: str):
        """Usable lines and block count of a section."""
        found = cache.get((a, b))
        if found is None:
            found = cache[(a, b)] = (graph.lines_for(a, b), graph.graph.edges[a, b]["blocks"])
        return found

    def sections(hop, rolling: bool, passing: bool):
        """(sections of a hop with their offsets and durations, total seconds)."""
        found = cache.get((hop, rolling, passing))
        if found is None:
            segments, total = [], 0  # (u, v, offset, duration, lines, blocks)
            for i, (a, b) in enumerate(zip(hop, hop[1:])):
                duration = run_time(a, b, i == 0 and not rolling, b == hop[-1] and not passing)
                segments.append((a, b, total, duration, *shape(a, b)))
                total += duration
            found = cache[(hop, rolling, passing)] = (segments, total)
        return found

    def is_new(leg, node, ready, high) -> bool:
        """Keeps a stopped state unless another is ready no later and may wait as long."""
        kept = best.setdefault((leg, node), [])
        for r, h in kept:
            if r <= ready and h >= high:
                return False
        kept.append((ready, high))
        return True

    remaining = time_to_go(links, goals, calls, cruise)
    order = itertools.count()
    queue: list = []
    best: Dict[tuple, list] = {}
    conflicts = 0

    # The train waits off the network until it needs its first platform
    first = calls[0]
    for track, windows, _ in tracks_for(origin, True, False):
        for low, high in windows:
            ready = int(max(start_time, first.not_before, low + first.dwell))
            if ready <= high:
                heapq.heappush(queue, (
                    ready + remaining[0].get(origin, 0), next(order),
                    ready, 0, origin, high, None, track, None
                ))

    while queue:
        _, _, ready, leg, node, leave_by, came_from, track, trail = heapq.heappop(queue)
        if leg == len(legs):
            moves: List[Move] = []
            while trail:
                hop_moves, trail = trail
                moves[:0] = hop_moves
            return moves, conflicts

        rolling = came_from is not None
        for hop in onward[leg].get(node, ()):
            if rolling and hop[1] == came_from:  # Cannot reverse without stopping
                continue
            end = hop[-1]
            next_leg = leg + (end == goals[leg])
            required = next_leg != leg
            dwell = calls[next_leg].dwell if required else 0
            stay = max(1, dwell)
            final = next_leg == len(legs)
            not_before = calls[next_leg].not_before if required and not final else 0

            for passing in ((False,) if required else (True, False)):
                segments, total = sections(hop, rolling, passing)
                targets = tracks_for(end, required, passing)
                depart = ready

                while targets and depart <= leave_by:
                    clear = depart
                    lines = []
                    for a, b, offset, duration, choices, blocks in segments:
                        at = depart + offset
                        free = None
                        for ln in choices:
                            found = table.earliest_clear(a, b, at, duration, margin, ln, blocks)
                            if free is None or found < free:
                                free, line = found, ln
                                if free <= at:
                                    break
                        lines.append(line)
                        clear = max(clear, free - offset)
                        if a in graph.junctions:  # One train at a time through a junction
                            for low, high in table.free_windows(a, 0):
                                if at < high:
                                    clear = max(clear, low - offset)
                                    break

                    if clear > depart:
                        retry = clear
                    else:
                        arrive = depart + total
                        retry = math.inf
                        for to_track, windows, ends in targets:
                            # First window that could still hold this train (the last never ends)
                            low, high = windows[bisect.bisect_left(ends, arrive + stay)]
                            if arrive < low:
                                retry = min(retry, low - total)
                                continue
                            wait_until = arrive if passing else max(arrive + dwell, not_before)
                            if wait_until <= high:
                                if passing:  # Cannot wait, so each arrival time is distinct
                                    key = (next_leg, end, hop[-2], arrive)
                                    fresh = key not in best
                                    best[key] = []
                                else:
                                    fresh = is_new(next_leg, end, wait_until, high)
                                if fresh:
                                    hop_moves = [
                                        Move(a, b, depart + off, depart + off + dur, ln,
                                             track if a == node else 0,
                                             to_track if b == end else 0)
                                        for (a, b, off, dur, _, _), ln in zip(segments, lines)
                                    ]
                                    ahead = 0 if final else remaining[next_leg].get(end, 0)
                                    heapq.heappush(queue, (
                                        (arrive if final else wait_until) + ahead, next(order),
                                        wait_until, next_leg, end,
                                        arrive if passing else high,
                                        hop[-2] if passing else None,
                                        to_track, (hop_moves, trail)
                                    ))
                            if high != math.inf:
                                retry = min(retry, high - total)  # Try a later window too
                            if passing:
                                break

                    if retry == math.inf:
                        break
                    later = grid(retry if retry > depart + 1 else depart + 1)
                    if depart < leave_by:
                        conflicts += (later - depart) // step or 1
                    depart = later

    return [], conflicts
