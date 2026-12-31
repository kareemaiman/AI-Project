"""
Smart Rail Data Importers.

Each turns a local file in a public format into the map file structure of
core/scenario_format.py. Only importers/online.py downloads anything.
"""

from importers.gtfs import import_gtfs
from importers.osm import import_osm
from importers.railml import import_railml
