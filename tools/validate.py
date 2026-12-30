"""
Command-line comparison with recorded arrivals.

The CSV needs the columns train_id, station, arrival (HH:MM).

Example:
    python -m tools.validate egypt observed.csv
"""

import argparse
import logging
import sys
from analysis.calibration import compare, read_observed
from core.config_manager import ConfigManager
from analysis.reports import plan_day
from tools.simulate import load_map


def main(argv=None) -> int:
    """Plans a map and reports how far its arrivals are from the recorded ones."""
    parser = argparse.ArgumentParser(description="Compare a simulation with recorded arrivals.")
    parser.add_argument("map")
    parser.add_argument("observed")
    parser.add_argument("--algorithm", default="FIRST_FIT")
    parser.add_argument("--tolerance", type=int, default=300, help="seconds")
    args = parser.parse_args(argv)
    logging.disable(logging.INFO)

    cfg = ConfigManager("data/config.json")
    graph, trains = load_map(args.map, cfg)
    _, events = plan_day(graph, trains, args.algorithm, cfg)
    result = compare(events, read_observed(args.observed), args.tolerance)
    if not result["matched"]:
        print("No recorded arrival matches a simulated train and station.")
        return 1
    print(f"Matched {result['matched']} arrivals ({len(result['unmatched'])} unmatched).")
    print(f"  mean error (simulated - recorded)  {result['mean_error_s'] / 60:+.1f} min")
    print(f"  mean absolute error                {result['mean_absolute_error_s'] / 60:.1f} min")
    print(f"  worst error                        {result['worst_error_s'] / 60:+.1f} min")
    print(f"  within {args.tolerance} s                      {result['within_tolerance']:.1%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
