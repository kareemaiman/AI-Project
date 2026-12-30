"""
Smart Rail Validation Against Observed Running.

Compares simulated arrival times with recorded ones. A small error on a real line is
the evidence needed before trusting what-if results; this module measures it, it
does not supply the data.
"""

import csv
from typing import Dict, List
from core.models import ScheduleEvent


def parse_clock(text: str) -> int:
    """Seconds after midnight from HH:MM or HH:MM:SS."""
    parts = [int(p) for p in text.strip().split(":")]
    if len(parts) not in (2, 3):
        raise ValueError(f"Not a time: '{text}'")
    return parts[0] * 3600 + parts[1] * 60 + (parts[2] if len(parts) == 3 else 0)


def read_observed(path: str) -> List[dict]:
    """Reads a CSV with columns train_id, station and arrival."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [
            {"train_id": int(row["train_id"]), "station": row["station"].strip(),
             "arrival": parse_clock(row["arrival"])}
            for row in csv.DictReader(f)
        ]


def compare(events: List[ScheduleEvent], observed: List[dict], tolerance: int = 300) -> Dict:
    """
    Matches each recorded arrival to the train's first simulated arrival there.

    Returns:
        dict: matched and unmatched counts, mean error (simulated minus recorded),
        mean absolute error, worst error and share within the tolerance, in seconds.
    """
    simulated: Dict[tuple, int] = {}
    for e in sorted(events, key=lambda e: e.end_time):
        simulated.setdefault((e.train_id, e.target), e.end_time)

    errors = []
    unmatched = []
    for row in observed:
        key = (row["train_id"], row["station"])
        if key in simulated:
            errors.append(simulated[key] - row["arrival"])
        else:
            unmatched.append(key)

    count = len(errors)
    return {
        "matched": count,
        "unmatched": unmatched,
        "mean_error_s": sum(errors) / count if count else None,
        "mean_absolute_error_s": sum(map(abs, errors)) / count if count else None,
        "worst_error_s": max(errors, key=abs) if count else None,
        "within_tolerance": sum(abs(e) <= tolerance for e in errors) / count if count else None,
    }
