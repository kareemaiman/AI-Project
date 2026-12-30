"""
Command-line schedule check: plans every map with every algorithm and validates the result.

Usage: python -m tools.check_schedules [--days N]
Exits with status 1 if any schedule breaks a rule.
"""

import argparse
import logging
import sys
from algorithms import ALGORITHM_REGISTRY
from core.config_manager import ConfigManager
from core.scenario_manager import ScenarioManager
from core.schedule_validator import validate_schedule
from core.simulation_engine import SimulationEngine


def run_and_validate(graph, trains, algorithm, cfg, days=1):
    """Simulates the given number of days and validates everything that was booked."""
    engine = SimulationEngine(graph, cfg)
    engine.set_algorithm(algorithm)

    booked = []
    plan = engine.scheduler.schedule_route

    def recording_plan(*args, **kwargs):
        result = plan(*args, **kwargs)
        booked.extend(result[0])
        return result

    engine.scheduler.schedule_route = recording_plan
    agents = {}
    engine.start(trains, agents, [])
    step = cfg.get("simulation", "seconds_per_frame", 60)
    for _ in range((days - 1) * cfg.get("simulation", "day_window_seconds", 86400) // step):
        engine.update_tick(agents, trains, step)

    return validate_schedule(
        graph, trains, booked, engine.scheduler.min_headway,
        engine.scheduler.dwell, engine.scheduler.default_platforms,
        engine.scheduler.acceleration, engine.scheduler.braking
    )


def main() -> int:
    """Validates all shipped maps and prints one line per map and algorithm."""
    parser = argparse.ArgumentParser(description="Validate schedules for every map.")
    parser.add_argument("--days", type=int, default=1, help="simulated days (default: 1)")
    args = parser.parse_args()
    logging.disable(logging.INFO)

    cfg = ConfigManager("data/config.json")
    scenarios = ScenarioManager("data/maps")
    failed = False
    for name in scenarios.scan_scenarios():
        graph, trains, _ = scenarios.load_scenario(name)
        if not trains:
            print(f"{name}: no trains, skipped")
            continue
        for algorithm in ALGORITHM_REGISTRY:
            report = run_and_validate(graph, trains, algorithm, cfg, max(1, args.days))
            failed = failed or not report.ok
            status = "OK  " if report.ok else "FAIL"
            print(f"{status} {name:<14} {algorithm:<16} events={report.events_checked:<6} "
                  f"peak_at_station={report.peak_station_occupancy}")
            for line in report.violations[:5]:
                print(f"       {line}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
