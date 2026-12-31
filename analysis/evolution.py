"""
Evolutionary search over sets of lines, optionally guided by a learned model.

A population of plans is bred: parents win small tournaments, a child takes some
lines from each and is then changed slightly. With a model, many children are
bred for every one actually rated, and only the most promising are rated.
"""

import time
from typing import Callable, List, Optional
from analysis.lines import Line


def crossover(search, first: tuple, second: tuple, trains: int) -> tuple:
    """A child with some lines of each parent, using no more than the trains there are."""
    pool = list(first) + list(second)
    search.rng.shuffle(pool)
    target = search.rng.randint(1, max(len(first), len(second)))
    child, used = {}, 0
    for line in pool:
        if len(child) >= target or used >= trains:
            break
        if line.stops not in child:
            child[line.stops] = min(line.trains, trains - used)
            used += child[line.stops]
    keys = list(child)
    for _ in range(trains - used):  # Spare trains go to random lines
        child[search.rng.choice(keys)] += 1
    return tuple(Line(stops, n) for stops, n in child.items())


def _random_plan(search, trains: int) -> tuple:
    count = search.rng.randint(1, min(trains, 8))
    chosen = search.rng.sample(search.candidates, min(count, len(search.candidates)))
    share = [1] * len(chosen)
    for _ in range(trains - len(chosen)):
        share[search.rng.randrange(len(chosen))] += 1
    return tuple(Line(stops, n) for stops, n in zip(chosen, share))


def _breed(search, scored: list, trains: int, rates: dict) -> tuple:
    def winner():
        return min(search.rng.sample(scored, min(rates["tournament"], len(scored))), key=lambda x: x[0])[1]

    child = winner()
    if search.rng.random() < rates["crossover_rate"]:
        child = crossover(search, child, winner(), trains)
    if search.rng.random() < rates["mutation_rate"]:
        for _ in range(search.rng.randint(1, 2)):
            child = search.neighbour(child, trains) or child
    return child


def evolve(search, trains: int, seconds: float, stop: Callable[[], bool] = lambda: False,
           model=None) -> List[tuple]:
    """
    Breeds plans until the time is up.

    Args:
        search: The planner.Search holding candidates, ratings and settings.
        model: A surrogate.Surrogate to screen children, or None.
    """
    if trains < 1 or not search.candidates:
        return []
    start, rates = time.time(), search.settings
    size = rates["population"]
    scored: list = []

    def rate(plan: tuple) -> None:
        value = search.cost(plan)
        scored.append((value, plan))
        if model:
            model.remember(plan, value)

    covered = search.cover(trains)[1]
    for plan in [covered] + [_random_plan(search, trains) for _ in range(size - 1)]:
        rate(plan)
        if stop() or time.time() > start + seconds:
            break
    while time.time() < start + seconds and not stop():
        scored.sort(key=lambda x: x[0])
        scored = scored[:size]
        survivors = scored[:rates["elite"]]
        count = max(1, size - len(survivors))
        if model and model.ready():
            guesses = [_breed(search, scored, trains, rates) for _ in range(count * rates["pool_factor"])]
            children = model.pick(guesses, count)
        else:
            children = [_breed(search, scored, trains, rates) for _ in range(count)]
        parents = list(scored)
        for child in children:
            rate(child)
            if time.time() > start + seconds:
                break
        scored = survivors + [x for x in scored if x not in parents]
        if len(scored) < 2:
            scored = parents
    return [plan for _, plan in search.best]
