"""
Smart Rail Scenario Manager & JSON Serialization Engine.

Scans, loads, validates, and exports railway topology maps and train manifests
to and from JSON files located in data/maps/.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from core.logger import get_logger
from core.models import RailwayGraph, RouteConfig
from core.scenario_format import graph_from_dict, scenario_to_dict, trains_from_dict


class ScenarioManager:
    """Manages discovery, loading, and persistence of railway maps in JSON format."""

    def __init__(self, maps_dir: str = "data/maps"):
        """Initializes scenario manager with target maps directory."""
        self.maps_dir = Path(maps_dir)
        self.maps_dir.mkdir(parents=True, exist_ok=True)
        self.available_scenarios: Dict[str, Path] = {}
        self.scan_scenarios()

    def scan_scenarios(self) -> List[str]:
        """
        Scans data/maps/ for all available .json scenario files.

        Returns:
            List[str]: Alphabetically sorted list of scenario names.
        """
        logger = get_logger()
        self.available_scenarios.clear()
        for json_file in sorted(self.maps_dir.glob("*.json")):
            key = json_file.stem.upper()
            self.available_scenarios[key] = json_file

        logger.info(f"Discovered {len(self.available_scenarios)} scenario maps in {self.maps_dir}")
        return list(self.available_scenarios.keys())

    def load_scenario(
        self,
        name: str,
        default_speed_kmh: float = 100.0
    ) -> Tuple[RailwayGraph, Dict[int, RouteConfig], str]:
        """
        Loads a railway graph and train manifest from a named JSON map file.

        Args:
            name: Scenario key or file stem (e.g. 'EGYPT', 'HUB').
            default_speed_kmh: Speed limit for tracks that do not set one.

        Returns:
            Tuple: (Configured RailwayGraph, Dict of RouteConfig, Status message)
        """
        logger = get_logger()
        key = name.strip().upper()
        if key not in self.available_scenarios:
            # Fallback to first available or empty
            if self.available_scenarios:
                key = next(iter(self.available_scenarios.keys()))
                logger.warning(f"Scenario '{name}' not found. Defaulting to '{key}'.")
            else:
                return RailwayGraph(default_speed_kmh), {}, "No maps found."

        target_file = self.available_scenarios[key]
        try:
            with open(target_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            graph = graph_from_dict(data, default_speed_kmh)
            trains = trains_from_dict(data, graph)
            logger.info(f"Loaded scenario '{key}' ({len(graph.cached_pos)} stations, {len(trains)} trains).")
            return graph, trains, f"Loaded {key}"

        except Exception as e:
            logger.error(f"Failed to load scenario from {target_file}: {e}")
            return RailwayGraph(default_speed_kmh), {}, f"Error loading {key}: {e}"

    def save_scenario(
        self,
        name: str,
        graph: RailwayGraph,
        trains: Dict[int, RouteConfig],
        description: str = "Custom user-authored railway topology."
    ) -> Tuple[bool, str]:
        """
        Serializes the current network topology and train fleet into a JSON file.

        Args:
            name: Filename or map title (e.g. 'Cairo_Suburban').
            graph: Active RailwayGraph instance.
            trains: Active dictionary of RouteConfigs.
            description: Optional summary description.

        Returns:
            Tuple[bool, str]: (Success status, user-facing feedback message)
        """
        logger = get_logger()
        safe_name = "".join(c for c in name.strip() if c.isalnum() or c in ("_", "-")).lower()
        if not safe_name:
            safe_name = "custom_map"

        file_path = self.maps_dir / f"{safe_name}.json"

        payload = scenario_to_dict(name.strip(), description, graph, trains)

        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            self.scan_scenarios()
            logger.info(f"Saved custom scenario to {file_path}")
            return True, f"Saved '{safe_name}.json' successfully!"
        except Exception as e:
            logger.error(f"Failed to save scenario to {file_path}: {e}")
            return False, f"Error saving map: {e}"
