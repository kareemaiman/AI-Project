"""
Plans routes and a timetable for a map's trains.

Examples:
    python -m tools.plan egypt --trains 8
    python -m tools.plan cairo_alexandria --trains 30 --seconds 60 --csv timetable.csv
"""

import argparse
import sys
from analysis.plan_check import Measured, make_plan, write_timetable
from analysis import variables
from analysis.variables import METHODS
from core.config_manager import ConfigManager
from core.scenario_manager import ScenarioManager


def summary(measured: Measured) -> str:
    """One line of figures, in minutes."""
    p = measured.passengers
    crowding = (f", {p.left:.1%} do not fit, fullest section {p.busiest:.0%} of seats" if p.busiest else "")
    return (f"journey {p.journey / 60:.0f} (wait {p.wait / 60:.0f}, ride {p.ride / 60:.0f}), "
            f"{p.changes:.2f} changes, {p.served:.0%} of journeys possible, "
            f"trains held {measured.hold / 60:.0f} per trip{crowding}")


def main(argv=None) -> int:
    """Plans and prints the result; optionally saves the map and timetable."""
    parser = argparse.ArgumentParser(description="Find routes and a timetable for a map.")
    parser.add_argument("map", help="map name, e.g. egypt")
    parser.add_argument("--trains", type=int, help="trains available (default: as many as the map has, or 8)")
    parser.add_argument("--passengers", type=int, help="passengers a day, so that trains can fill up")
    parser.add_argument("--seconds", type=float, help="time to search")
    parser.add_argument("--method", choices=list(METHODS), help="how to search")
    parser.add_argument("--csv", help="write the day's timetable here")
    parser.add_argument("--save", help="save the map with the planned trains under this new name")
    parser.add_argument("--maps", default="data/maps", help="folder of map files")
    args = parser.parse_args(argv)

    cfg = ConfigManager()
    variables.load_saved(cfg, variables.settings_path)  # The values set in the Planner tab
    if args.method:
        variables.set_value(cfg, "planner", "method", args.method)
    if args.passengers is not None:
        variables.set_value(cfg, "planner", "daily_passengers", args.passengers)
    maps = ScenarioManager(args.maps)
    if args.map.upper() not in maps.scan_scenarios():
        print(f"No map called {args.map}.")
        return 1
    if args.save and args.save.upper() in maps.scan_scenarios():
        print(f"{args.save} already exists.")
        return 1
    graph, current, _ = maps.load_scenario(args.map)
    plan = make_plan(graph, cfg, args.trains or cfg.get("planner", "trains") or len(current) or 8,
                     args.seconds or cfg.get("planner", "seconds"), current)
    if plan is None:
        print("No plan found. The map needs at least two linked stations.")
        return 1
    if plan.current:
        print("Current:", summary(plan.current))
    print("Planned:", summary(plan.result))
    first = min(plan.trains)
    for line in plan.lines:
        print(f"  trains {first}-{first + line.trains - 1}: {' - '.join(line.stops)}")
        first += line.trains
    if plan.idle:
        print(f"{plan.idle} trains left out: more would only cause queues.")
    if args.csv:
        write_timetable(args.csv, plan)
        print(f"Wrote {args.csv}")
    if args.save:
        print(maps.save_scenario(args.save, graph, plan.trains, "Planned service.")[1])
    return 0


if __name__ == "__main__":
    sys.exit(main())
