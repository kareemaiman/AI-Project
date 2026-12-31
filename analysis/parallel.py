"""
Several searches at once, each with its own seed, keeping the best plans of all.

A single search can settle on a mediocre plan by bad luck; independent ones are
much less likely to all do so.
"""

import multiprocessing
from concurrent.futures import ProcessPoolExecutor, wait
from typing import Callable, List, Optional, Tuple
from analysis.planner import Search
from core.config_manager import ConfigManager
from core.models import RailwayGraph

SEED_STEP = 10000  # Keeps the extra seeds clear of the ones a user would type
_cancel = None  # Set in each worker process


def _start_worker(event) -> None:
    global _cancel
    _cancel = event


def one_search(graph: RailwayGraph, cfg: ConfigManager, trains: int, seconds: float, seed: int,
               stop: Optional[Callable[[], bool]] = None) -> Tuple[list, int]:
    """(cost, plan) for the best plans of one search, and how many it tried."""
    stop = stop or (lambda: _cancel is not None and _cancel.is_set())
    search = Search(graph, cfg, seed)
    search.search(trains, seconds, stop)
    return search.best, search.rated


def search_all(graph: RailwayGraph, cfg: ConfigManager, trains: int, seconds: float,
               seed: Optional[int] = None, stop: Callable[[], bool] = lambda: False) -> Tuple[List[tuple], int]:
    """
    Runs the number of searches set in the settings, side by side.

    Returns the cheapest distinct plans among them and the total number tried.
    """
    seed = cfg.data["planner"]["seed"] if seed is None else seed
    count = cfg.data["planner"]["parallel"]
    seeds = [seed + i * SEED_STEP for i in range(count)]
    if count == 1:
        results = [one_search(graph, cfg, trains, seconds, seed, stop)]
    else:
        # "spawn": forking a program that has a window and threads is unsafe
        context = multiprocessing.get_context("spawn")
        event = context.Event()
        with ProcessPoolExecutor(count, context, _start_worker, (event,)) as pool:
            jobs = [pool.submit(one_search, graph, cfg, trains, seconds, s) for s in seeds]
            pending = set(jobs)
            while pending:
                pending = wait(pending, timeout=0.2).not_done
                if stop():
                    event.set()
            results = [job.result() for job in jobs]

    plans: List[tuple] = []
    for _, plan in sorted((x for best, _ in results for x in best), key=lambda x: x[0]):
        if all(set(plan) != set(other) for other in plans):
            plans.append(plan)
    return plans[:cfg.data["planner"]["finalists"]], sum(rated for _, rated in results)
