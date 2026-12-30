"""
Command-line booking-order optimiser.

Example:
    python -m tools.optimise egypt --iterations 300
    .venv/bin/python -m tools.optimise hub --exact --seconds 60
"""

import argparse
import logging
import sys
from core.config_manager import ConfigManager
from analysis.optimiser import optimise_order
from tools.simulate import load_map


def exact(graph, trains, cfg, seconds: float) -> int:
    """Runs the CP-SAT planner and reports it against first-fit."""
    try:
        from analysis.cpsat import solve_exact
    except ImportError:
        print("--exact needs OR-Tools: pip install -r requirements-exact.txt")
        return 1
    result = solve_exact(graph, trains, cfg, seconds)
    print("One trip per train on shortest paths. Weighted journey time in hours:")
    print(f"  {'first-fit':<16} {result.baseline / 3600:10.2f}")
    print(f"  {'CP-SAT':<16} {result.cost / 3600:10.2f}")
    print(f"  {'proven minimum':<16} {result.bound / 3600:10.2f}")
    print("Proven optimal for this model." if result.optimal
          else "Time limit reached; not proven optimal.")
    return 0


def main(argv=None) -> int:
    """Optimises one map and prints the result against the baselines."""
    parser = argparse.ArgumentParser(description="Find a better booking order.")
    parser.add_argument("map", help="map name or JSON file")
    parser.add_argument("--iterations", type=int, default=200)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--exact", action="store_true", help="solve with OR-Tools CP-SAT")
    parser.add_argument("--seconds", type=float, default=30.0, help="time limit for --exact")
    args = parser.parse_args(argv)
    logging.disable(logging.INFO)

    cfg = ConfigManager("data/config.json")
    graph, trains = load_map(args.map, cfg)
    if not trains:
        print("This map has no trains to plan.")
        return 1
    if args.exact:
        return exact(graph, trains, cfg, args.seconds)
    result = optimise_order(graph, trains, cfg, args.iterations, args.seed)
    print(f"Tried {result.plans_tried} plans. Weighted journey time in hours:")
    for name, cost in result.baselines.items():
        print(f"  {name:<16} {cost / 3600:10.2f}")
    print(f"  {'best found':<16} {result.cost / 3600:10.2f}")
    print("Booking order:", ", ".join(f"#{t}" for t in result.order))
    return 0


if __name__ == "__main__":
    sys.exit(main())
