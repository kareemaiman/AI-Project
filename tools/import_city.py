"""
Imports a place's railway from OpenStreetMap by name.

Examples:
    python -m tools.import_city "Alexandria, Egypt"
    python -m tools.import_city London --urban --pick 2
"""

import argparse
import sys
from core.config_manager import ConfigManager
from importers.online import ImportFailed, import_place, search_places


def main(argv=None) -> int:
    """Finds the place and writes its map file."""
    parser = argparse.ArgumentParser(description="Import a city's or country's railway.")
    parser.add_argument("place", help="city, region or country")
    parser.add_argument("--urban", action="store_true", help="include metro, light rail and trams")
    parser.add_argument("--pick", type=int, default=1, help="which search match to use (default 1)")
    parser.add_argument("--maps", default="data/maps", help="folder for the map file")
    args = parser.parse_args(argv)

    cfg = ConfigManager()
    try:
        places = search_places(cfg, args.place)
        if not 1 <= args.pick <= len(places):
            print(f"No match number {args.pick}; found {len(places)}.")
            return 1
        for number, place in enumerate(places, 1):
            print(f"{'*' if number == args.pick else ' '} {number}. {place.label}")
        path, data = import_place(cfg, places[args.pick - 1], args.maps, args.urban)
    except ImportFailed as error:
        print(error)
        return 1
    print(f"Wrote {path}: {len(data['stations'])} stations, {len(data['tracks'])} sections.")
    print("Data (c) OpenStreetMap contributors (ODbL).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
