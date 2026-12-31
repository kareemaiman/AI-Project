"""
Compares the search methods, giving each the same time on the same maps.

Example:
    python -m tools.benchmark egypt:8 cairo_alexandria:30 --seconds 20 --seeds 3
"""

import argparse
import statistics
import sys
from analysis.plan_check import make_plan
from analysis.variables import METHODS
from core.config_manager import ConfigManager
from core.scenario_manager import ScenarioManager


def compare(graph, cfg, trains: int, seconds: float, seeds: int, methods) -> dict:
    """Per method: average rank (lower is better), journey minutes and plans tried."""
    results = {}
    for method in methods:
        cfg.data["planner"] = {**cfg.data["planner"], "method": method}
        plans = [make_plan(graph, cfg, trains, seconds, seed=seed) for seed in range(1, seeds + 1)]
        plans = [p for p in plans if p]
        if plans:
            results[method] = tuple(statistics.mean(values) for values in (
                [p.result.rank / 60 for p in plans], [p.result.passengers.journey / 60 for p in plans],
                [p.rated for p in plans]))
    return results


def main(argv=None) -> int:
    """Prints one table per map."""
    parser = argparse.ArgumentParser(description="Compare the planner's search methods.")
    parser.add_argument("cases", nargs="+", help="MAP:TRAINS, e.g. egypt:8")
    parser.add_argument("--seconds", type=float, default=20.0, help="search time for each run")
    parser.add_argument("--seeds", type=int, default=3, help="runs to average")
    parser.add_argument("--methods", nargs="+", choices=list(METHODS), default=list(METHODS))
    parser.add_argument("--maps", default="data/maps", help="folder of map files")
    parser.add_argument("--parallel", type=int, default=1, help="searches per run (default 1)")
    args = parser.parse_args(argv)

    cfg, maps = ConfigManager(), ScenarioManager(args.maps)
    cfg.data["planner"] = {**cfg.data["planner"], "parallel": args.parallel}
    for case in args.cases:
        name, _, count = case.partition(":")
        if name.upper() not in maps.scan_scenarios() or not count.isdigit():
            print(f"Cannot run {case}: use MAP:TRAINS with an existing map.")
            return 1
        graph, _, _ = maps.load_scenario(name)
        print(f"\n{name}, {count} trains, {args.seconds:g}s, {args.seeds} runs (lower is better)")
        print(f"{'method':32}{'score':>8}{'journey':>9}{'tried':>9}")
        rows = compare(graph, cfg, int(count), args.seconds, args.seeds, args.methods)
        for method, (rank, journey, rated) in sorted(rows.items(), key=lambda kv: kv[1][0]):
            print(f"{METHODS[method]:32}{rank:8.0f}{journey:9.0f}{rated:9.0f}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
