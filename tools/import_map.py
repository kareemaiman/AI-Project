"""
Command-line map import.

Examples:
    python -m tools.import_map osm extract.json data/maps/region.json
    python -m tools.import_map gtfs feed.zip data/maps/timetable.json --service WEEKDAY
    python -m tools.import_map railml network.xml data/maps/network.json
"""

import argparse
import json
import sys
from pathlib import Path
from importers import import_gtfs, import_osm, import_railml


def main(argv=None) -> int:
    """Converts one input file into a map file."""
    parser = argparse.ArgumentParser(description="Import railway data into a map file.")
    parser.add_argument("format", choices=["osm", "gtfs", "railml"])
    parser.add_argument("source", help="input file or folder")
    parser.add_argument("target", help="map file to write")
    parser.add_argument("--service", help="GTFS service_id to keep")
    parser.add_argument("--limit", type=int, help="most GTFS trips to keep")
    parser.add_argument("--force", action="store_true", help="overwrite an existing map")
    args = parser.parse_args(argv)

    target = Path(args.target)
    if target.exists() and not args.force:
        print(f"{target} already exists; use --force to replace it.")
        return 1
    if args.format == "osm":
        data = import_osm(args.source)
    elif args.format == "gtfs":
        data = import_gtfs(args.source, args.service, args.limit)
    else:
        data = import_railml(args.source)
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {target}: {len(data['stations'])} stations, {len(data['tracks'])} sections, "
          f"{len(data['trains'])} trains.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
