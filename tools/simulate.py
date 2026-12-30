"""
Command-line what-if studies.

Plans each map, runs many randomised days and compares the results.

Examples:
    python -m tools.simulate egypt --runs 200
    python -m tools.simulate egypt egypt_loop.json --algorithm PRIORITY_EDF --json result.json
    python -m tools.simulate egypt --close "Cairo,Suez,60,180"
"""

import argparse
import json
import logging
import sys
from pathlib import Path
from algorithms import ALGORITHM_REGISTRY
from core.config_manager import ConfigManager
from analysis.reports import run_scenario
from core.scenario_format import graph_from_dict, trains_from_dict


def load_map(name: str, cfg: ConfigManager):
    """Loads a map by file path or by name under data/maps."""
    path = Path(name)
    if not path.is_file():
        path = Path("data/maps") / f"{name.lower()}.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    graph = graph_from_dict(data, cfg.get("simulation", "default_speed_kmh", 100.0))
    return graph, trains_from_dict(data, graph)


def parse_closure(text: str) -> tuple:
    """Turns "A,B,from_min,to_min" (section) or "A,from_min,to_min" (station) into a closure."""
    parts = [p.strip() for p in text.split(",")]
    if len(parts) == 4:
        return ("track", frozenset(parts[:2]), int(parts[2]) * 60, int(parts[3]) * 60)
    if len(parts) == 3:
        return ("station", parts[0], int(parts[1]) * 60, int(parts[2]) * 60)
    raise ValueError(f"Cannot read closure '{text}'")


def format_report(name: str, result: dict) -> str:
    """Readable summary of one scenario."""
    overall = result["overall"]
    busiest = sorted(result["capacity_use"].items(), key=lambda kv: -kv[1])[:3]
    lines = [
        f"== {name} ({result['algorithm']}, {result['runs']} days)",
        f"  punctual arrivals   {overall['punctuality']:.1%} of {overall['calls']}",
        f"  delay mean / p95 / max   {overall['mean_s'] / 60:.1f} / "
        f"{overall['p95_s'] / 60:.1f} / {overall['max_s'] / 60:.1f} min",
        "  busiest sections    " + ", ".join(f"{k} {v:.0%}" for k, v in busiest),
    ]
    if result["unroutable_trains"]:
        lines.append(f"  COULD NOT BE PLANNED: trains {result['unroutable_trains']}")
    if result["schedule_violations"]:
        lines.append(f"  SCHEDULE ERRORS: {result['schedule_violations']}")
    if result["missed_connections_per_day"]:
        lines.append(f"  missed connections per day   {result['missed_connections_per_day']:.2f}")
    if result["deadlocked_days"]:
        lines.append(f"  days ending in a circular wait   {result['deadlocked_days']}")
    return "\n".join(lines)


def main(argv=None) -> int:
    """Parses arguments, runs each scenario and prints or saves the comparison."""
    parser = argparse.ArgumentParser(description="Randomised-day railway studies.")
    parser.add_argument("maps", nargs="+", help="map names or JSON files; several are compared")
    parser.add_argument("--algorithm", default="FIRST_FIT", choices=sorted(ALGORITHM_REGISTRY))
    parser.add_argument("--runs", type=int, default=100)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--close", action="append", default=[], help="unplanned closure, repeatable")
    parser.add_argument("--json", help="also write full results to this file")
    args = parser.parse_args(argv)
    logging.disable(logging.INFO)

    cfg = ConfigManager("data/config.json")
    closures = [parse_closure(c) for c in args.close]
    results = {}
    for name in args.maps:
        graph, trains = load_map(name, cfg)
        results[name] = run_scenario(graph, trains, args.algorithm, cfg, args.runs, args.seed, closures)
        print(format_report(name, results[name]))
    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
