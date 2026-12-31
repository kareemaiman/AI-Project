"""
Runs the planner's search on Mandl's benchmark network and reports the published measures.

The data is not part of this repository. Put MandlTravelTimes.txt and
MandlDemand.txt (the files of Mumford's benchmark set) in data/benchmarks/mandl.

Example:
    python -m tools.mandl --routes 6 --seconds 20 --seeds 10
"""

import argparse
import itertools
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from analysis import tndp
from analysis.variables import METHODS
from core.config_manager import ConfigManager


def run(job: tuple) -> tuple:
    """(shortest_only, method, seed, result, routes) for one search."""
    folder, routes, seconds, shortest_only, method, seed = job
    data = tndp.load(folder)
    found = tndp.solve(data, ConfigManager(), routes, seconds, seed, shortest_only, method)
    return shortest_only, method, seed, tndp.evaluate(data, found), found


def report(rows: list) -> None:
    """One line per method and route choice, averaged over the seeds."""
    print(f"{'routes offered':16}{'method':32}{'ATT':>7}{'best':>7}{'d0':>7}{'d1':>6}{'d2':>6}"
          f"{'dun':>6}{'length':>8}")
    for key, group in itertools.groupby(sorted(rows, key=lambda r: r[:2]), key=lambda r: r[:2]):
        results = [r[3] for r in group]
        mean = tndp.Result(*(statistics.mean(values) for values in zip(*results)))
        best = min(results, key=lambda r: (r.unserved, r.journey))
        print(f"{"planner's routes" if key[0] else 'any path':16}{METHODS[key[1]]:32}"
              f"{mean.journey / 60:7.2f}{best.journey / 60:7.2f}{mean.direct:7.2f}{mean.one:6.2f}"
              f"{mean.two:6.2f}{mean.unserved:6.2f}{mean.total_route / 60:8.0f}")


def main(argv=None) -> int:
    """Runs every method with the planner's routes and with any path, and prints the table."""
    parser = argparse.ArgumentParser(description="Run the search on Mandl's benchmark.")
    parser.add_argument("--data", default="data/benchmarks/mandl", help="folder holding the two files")
    parser.add_argument("--routes", type=int, default=6, help="routes in the set (default 6)")
    parser.add_argument("--seconds", type=float, default=20.0, help="time for each search")
    parser.add_argument("--seeds", type=int, default=10, help="searches to average")
    parser.add_argument("--methods", nargs="+", choices=list(METHODS), default=list(METHODS))
    parser.add_argument("--workers", type=int, default=6, help="searches run side by side")
    args = parser.parse_args(argv)
    try:
        tndp.load(args.data)
    except (OSError, ValueError) as error:
        print(f"Cannot read the benchmark files: {error}")
        return 1
    jobs = [(args.data, args.routes, args.seconds, shortest, method, seed)
            for shortest, method, seed in itertools.product(
                (True, False), args.methods, range(1, args.seeds + 1))]
    if args.workers > 1:
        with ProcessPoolExecutor(args.workers) as pool:
            rows = list(pool.map(run, jobs))
    else:
        rows = [run(job) for job in jobs]
    report(rows)
    best = min(rows, key=lambda r: (r[3].unserved, r[3].journey))
    print("Best route set:", " | ".join("-".join(str(int(s) + 1) for s in route) for route in best[4]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
