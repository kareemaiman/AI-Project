"""
Every number the planner depends on: where it lives in the configuration, what
it is called and the range it may take.
"""

import json
import math
from pathlib import Path
from typing import Dict, List, NamedTuple


class Variable(NamedTuple):
    """One adjustable setting."""
    group: str
    section: str  # Configuration section and key holding the value
    key: str
    label: str
    low: float
    high: float
    step: float
    decimals: int = 0  # 0: whole numbers


settings_path = Path("data/planner_settings.json")  # The user's values, not in the repository

METHODS = {
    "local": "Local search",
    "genetic": "Evolution",
    "tree": "Evolution + decision tree",
    "forest": "Evolution + random forest",
    "ann": "Evolution + small neural net",
}

_V = Variable
VARIABLES: List[Variable] = [
    _V("Service", "planner", "trains", "Trains available (0: as now)", 0, 60, 1),
    _V("Service", "planner", "seconds", "Seconds to search", 2, 600, 5),
    _V("Service", "planner", "seed", "Random seed", 0, 9999, 1),
    _V("Service", "planner", "parallel", "Searches run side by side", 1, 32, 1),
    _V("Passengers", "planner", "daily_passengers", "Passengers a day (0: trains never fill)", 0,
       20000000, 10000),
    _V("Passengers", "planner", "train_capacity", "Passengers per train", 20, 5000, 50),
    _V("Passengers", "planner", "peak_factor", "Busiest hour compared with average", 1, 6, 0.5, 1),
    _V("Passengers", "planner", "left_behind_minutes", "Cost of not fitting (min)", 0, 1000, 10),
    _V("Passengers", "planner", "change_penalty_seconds", "Cost of changing train (s)", 0, 3600, 30),
    _V("Passengers", "planner", "hold_weight", "Weight of trains held up", 0, 5, 0.05, 2),
    _V("Passengers", "planner", "unserved_hours", "Cost of an impossible journey (h)", 24, 500, 12),
    _V("Trains and track", "simulation", "station_dwell_seconds", "Stop at a station (s)", 0, 1800, 10),
    _V("Trains and track", "disruption", "min_turnaround_seconds", "Turnaround at line end (s)", 0, 7200, 60),
    _V("Trains and track", "simulation", "default_safety_margin_seconds", "Gap between trains (s)", 30, 1800, 10),
    _V("Trains and track", "simulation", "default_acceleration_ms2", "Acceleration (m/s²)", 0.1, 2, 0.05, 2),
    _V("Trains and track", "simulation", "default_braking_ms2", "Braking (m/s²)", 0.1, 2, 0.05, 2),
    _V("Trains and track", "simulation", "recovery_allowance_fraction", "Spare running time (share)", 0, 0.5,
       0.01, 2),
    _V("Search effort", "planner", "max_candidates", "Candidate routes", 10, 2000, 10),
    _V("Search effort", "planner", "route_choices", "Routes tried per station pair", 1, 8, 1),
    _V("Search effort", "planner", "max_detour", "Longest detour (times quickest)", 1, 3, 0.1, 2),
    _V("Search effort", "planner", "sample_origins", "Stations sampled when rating", 10, 500, 10),
    _V("Search effort", "planner", "finalists", "Plans checked in scheduler", 1, 20, 1),
    _V("Search effort", "planner", "busy_limit", "Track use before jammed (share)", 0.3, 1.5, 0.05, 2),
    _V("Search effort", "planner", "overload_cost", "Penalty for jammed track", 0, 100000, 600),
    _V("Evolution", "planner", "population", "Population size", 4, 500, 4),
    _V("Evolution", "planner", "elite", "Best kept unchanged", 0, 50, 1),
    _V("Evolution", "planner", "tournament", "Tournament size", 2, 20, 1),
    _V("Evolution", "planner", "crossover_rate", "Crossover rate", 0, 1, 0.05, 2),
    _V("Evolution", "planner", "mutation_rate", "Mutation rate", 0, 1, 0.05, 2),
    _V("Learned models", "planner", "pool_factor", "Guesses per plan tried", 1, 50, 1),
    _V("Learned models", "planner", "retrain_every", "Plans between retraining", 20, 2000, 20),
    _V("Learned models", "planner", "tree_depth", "Tree depth", 2, 30, 1),
    _V("Learned models", "planner", "forest_trees", "Trees in the forest", 5, 300, 5),
    _V("Learned models", "planner", "hidden_units", "Neurons per layer", 4, 256, 4),
    _V("Learned models", "planner", "learning_rate", "Learning rate", 0.0005, 0.1, 0.001, 4),
]


def value_of(cfg, variable: Variable) -> float:
    """The variable's value now."""
    return cfg.data[variable.section][variable.key]


def set_value(cfg, section: str, key: str, value) -> None:
    """Changes one setting without altering any dictionary shared with others."""
    cfg.data[section] = {**cfg.data.get(section, {}), key: value}


def snapshot(cfg) -> Dict[str, object]:
    """Every adjustable setting and the method, by 'section.key'."""
    values = {f"{v.section}.{v.key}": value_of(cfg, v) for v in VARIABLES}
    values["planner.method"] = cfg.data["planner"]["method"]
    return values


def apply(cfg, values: Dict[str, object]) -> None:
    """Uses saved values, skipping unknown ones and keeping numbers within range."""
    for v in VARIABLES:
        given = values.get(f"{v.section}.{v.key}")
        if isinstance(given, (int, float)) and math.isfinite(given):
            clamped = min(v.high, max(v.low, given))
            set_value(cfg, v.section, v.key, round(clamped, v.decimals) if v.decimals else int(round(clamped)))
    if values.get("planner.method") in METHODS:
        set_value(cfg, "planner", "method", values["planner.method"])


def load_saved(cfg, path: Path) -> None:
    """Applies the settings file, if there is a readable one."""
    try:
        values = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if isinstance(values, dict):
        apply(cfg, values)


def save(cfg, path: Path) -> None:
    """Writes the settings file."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(snapshot(cfg), indent=2), encoding="utf-8")
