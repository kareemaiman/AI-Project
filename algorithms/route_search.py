"""
Smart Rail Whole-Journey Space-Time Search.

Finds the earliest arrival for a multi-stop route under track spacing and station
platform limits. The whole journey is found before anything is booked, so a train
never holds a platform while having nowhere to go.
"""

import heapq
import itertools
import math
from typing import Dict, List, Optional, Tuple

Move = Tuple[str, str, int, int]  # (source, target, departure, arrival)


def search_journey(
    table,
    legs: List[List[List[str]]],
    start_time: int,
    step: int,
    margin: float,
    dwell: int,
    capacity,
    run_time
) -> Tuple[List[Move], int]:
    """
    Earliest-arrival search over (leg, station, free-platform window).

    Args:
        table: ReservationTable holding track and platform bookings.
        legs: For each leg, one or more candidate station paths.
        start_time: Earliest departure.
        step: How far apart retry departures are.
        margin: Required headway on each track segment.
        dwell: Wait at each requested stop.
        capacity: Function returning the platform count of a station.
        run_time: Function returning this train's seconds on segment (u, v).

    Returns:
        Tuple[List[Move], int]: (Movements in order, rejected departure attempts)
    """
    links: List[Dict[str, set]] = []
    for paths in legs:
        adjacent: Dict[str, set] = {}
        for path in paths:
            for u, v in zip(path, path[1:]):
                adjacent.setdefault(u, set()).add(v)
        links.append(adjacent)
    goals = [paths[0][-1] for paths in legs]
    origin = legs[0][0][0]

    def grid(t: float) -> int:
        return int(start_time + math.ceil((t - start_time) / step) * step)

    order = itertools.count()
    queue: list = []
    best: Dict[tuple, int] = {}
    conflicts = 0

    # The train waits off the network until it needs its first platform
    for low, high in table.free_windows(origin, capacity(origin)):
        ready = int(max(start_time, low + dwell))
        if ready <= high:
            heapq.heappush(queue, (ready, next(order), ready, 0, origin, high, None))

    while queue:
        _, _, ready, leg, node, leave_by, trail = heapq.heappop(queue)
        if leg == len(legs):
            moves: List[Move] = []
            while trail:
                move, trail = trail
                moves.append(move)
            return moves[::-1], conflicts

        for nxt in sorted(links[leg].get(node, ())):
            weight = run_time(node, nxt)
            next_leg = leg + (nxt == goals[leg])
            stay = dwell if next_leg != leg else 1
            windows = table.free_windows(nxt, capacity(nxt))
            depart = ready

            while depart <= leave_by:
                clear = table.earliest_clear(node, nxt, depart, weight, margin)
                if clear > depart:
                    retry = clear
                else:
                    arrive = depart + weight
                    # First window that could still hold this train
                    index = next(i for i, (_, high) in enumerate(windows) if arrive + stay <= high)
                    low, high = windows[index]
                    if arrive < low:
                        retry = low - weight
                    else:
                        key = (next_leg, nxt, index)
                        if arrive < best.get(key, math.inf):
                            best[key] = arrive
                            wait = dwell if next_leg != leg else 0
                            heapq.heappush(queue, (
                                arrive, next(order), arrive + wait, next_leg, nxt, high,
                                ((node, nxt, depart, arrive), trail)
                            ))
                        if high == math.inf:
                            break
                        retry = high - weight  # Look for a later window too
                later = max(grid(retry), grid(depart + 1))
                conflicts += (later - depart) // step or 1
                depart = later

    return [], conflicts
