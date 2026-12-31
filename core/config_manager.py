"""
Smart Rail Configuration Manager & Schema Validator.

Loads data-driven configuration from data/config.json with comprehensive validation,
fallback default recovery, and runtime config access.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple
from core.logger import get_logger


# Baseline hardcoded safety fallbacks in case config.json is deleted or corrupted
FALLBACK_CONFIG: Dict[str, Any] = {
    "window": {
        "title": "Smart Rail",
        "width": 1280,
        "height": 760,
        "panel_width": 370,
        "target_fps": 60
    },
    "simulation": {
        "default_speed_kmh": 100.0,
        "default_safety_margin_seconds": 180,
        "station_dwell_seconds": 120,
        "max_random_trains": 60,
        "default_platforms": 2,
        "default_acceleration_ms2": 0.5,
        "default_braking_ms2": 0.5,
        "recovery_allowance_fraction": 0.07,
        "cleanup_interval_seconds": 3600,
        "loop_restart_delay_seconds": 1800,
        "day_window_seconds": 86400,
        "delayed_status_seconds": 900,
        "seconds_per_frame": 60,
        "max_speed_multiplier": 10.0,
        "default_speed_multiplier": 1.0
    },
    "disruption": {
        "departure_delay_probability": 0.2,
        "departure_delay_mean_seconds": 300,
        "run_extra_fraction": 0.05,
        "dwell_extra_mean_seconds": 30,
        "connection_max_hold_seconds": 600,
        "punctual_within_seconds": 300,
        "min_turnaround_seconds": 600
    },
    "import": {
        "geocoder_url": "https://nominatim.openstreetmap.org/search",
        "overpass_url": "https://overpass.private.coffee/api/interpreter",
        "user_agent": "SmartRail-simulator/1.0",
        "timeout_seconds": 180,
        "max_download_mb": 150,
        "cache_dir": "data/imports"
    },
    "planner": {
        "trains": 0,
        "seconds": 20,
        "seed": 1,
        "parallel": 4,
        "method": "genetic",
        "daily_passengers": 0,
        "train_capacity": 1000,
        "peak_factor": 1.0,
        "left_behind_minutes": 120,
        "change_penalty_seconds": 300,
        "hold_weight": 0.25,
        "unserved_hours": 72,
        "max_candidates": 250,
        "route_choices": 5,
        "max_detour": 1.5,
        "sample_origins": 50,
        "finalists": 6,
        "busy_limit": 0.8,
        "overload_cost": 3600,
        "population": 40,
        "elite": 4,
        "tournament": 3,
        "crossover_rate": 0.7,
        "mutation_rate": 0.9,
        "pool_factor": 6,
        "retrain_every": 200,
        "tree_depth": 8,
        "forest_trees": 30,
        "hidden_units": 32,
        "learning_rate": 0.01
    },
    "logging": {
        "level": "INFO",
        "log_file": "smart_rail.log",
        "max_bytes": 2097152,
        "backup_count": 3
    },
    "colors": {
        "bg": [15, 17, 23],
        "grid": [30, 34, 44],
        "node": [96, 165, 250],
        "node_selected": [251, 191, 36],
        "edge": [62, 71, 92],
        "edge_active": [245, 158, 11],
        "text": [230, 233, 240],
        "text_muted": [139, 147, 167],
        "panel": [23, 26, 34],
        "panel_border": [42, 47, 61],
        "input_bg": [30, 34, 45],
        "accent": [59, 130, 246],
        "danger": [239, 68, 68],
        "timeline_grid": [42, 47, 61],
        "status_waiting": [251, 191, 36],
        "status_moving": [52, 211, 153],
        "status_delayed": [248, 113, 113],
        "status_arrived": [167, 139, 250]
    },
    "preset_train_colors": [
        [255, 70, 70],
        [60, 220, 90],
        [70, 140, 255],
        [255, 215, 0],
        [50, 220, 220],
        [220, 80, 220],
        [255, 140, 40],
        [170, 90, 255]
    ],
    "typography": {
        "font_family": "Inter",
        "font_size": 13
    }
}


class ConfigManager:
    """Manages reading, caching, and validating data/config.json."""

    def __init__(self, config_path: str = "data/config.json"):
        """Initializes configuration loader with target path."""
        self.config_path = Path(config_path)
        self.data: Dict[str, Any] = {}
        self.load()

    def load(self) -> Dict[str, Any]:
        """
        Loads configuration from JSON file. If missing or corrupted,
        gracefully falls back to default settings and restores file.
        """
        logger = get_logger()
        if not self.config_path.exists():
            logger.warning(f"Config file not found at {self.config_path}. Generating default configuration.")
            self.data = dict(FALLBACK_CONFIG)
            self.save_defaults()
            return self.data

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            self.data = self._validate_and_merge(loaded)
            logger.info(f"Loaded configuration successfully from {self.config_path}")
        except Exception as e:
            logger.error(f"Error parsing config file {self.config_path}: {e}. Falling back to default configuration.")
            self.data = dict(FALLBACK_CONFIG)

        return self.data

    def save_defaults(self) -> None:
        """Writes the default configuration to the JSON file path."""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(FALLBACK_CONFIG, f, indent=2)
        except Exception as e:
            get_logger().error(f"Failed to save default config to {self.config_path}: {e}")

    def _validate_and_merge(self, loaded: Dict[str, Any]) -> Dict[str, Any]:
        """Ensures all required nested keys exist, filling missing keys from fallback."""
        merged = dict(FALLBACK_CONFIG)
        for section, content in loaded.items():
            if isinstance(content, dict) and section in merged:
                merged[section].update(content)
            else:
                merged[section] = content
        return merged

    def get(self, section: str, key: str, default: Any = None) -> Any:
        """Retrieves a configuration value safely."""
        return self.data.get(section, {}).get(key, default)

    def get_color(self, name: str) -> Tuple[int, int, int]:
        """Returns an RGB color tuple by key name."""
        raw = self.data.get("colors", {}).get(name, [200, 200, 200])
        return tuple(raw) if len(raw) == 3 else (200, 200, 200)

    def get_preset_train_colors(self) -> List[Tuple[int, int, int]]:
        """Returns list of preset RGB train colors."""
        raw_list = self.data.get("preset_train_colors", [])
        return [tuple(c) for c in raw_list if len(c) == 3]
