"""
Smart Rail Train Performance Physics.

Constant-rate acceleration and braking, adjusted for gradient, up to a speed limit.
"""

import math
from typing import Optional, Tuple

GRAVITY = 9.81
MINIMUM_RATE = 0.05  # m/s²; keeps a train on a steep gradient moving, very slowly


def gradient_rates(acceleration: float, braking: float, gradient_permille: float) -> Tuple[float, float]:
    """
    Adjusts level-track rates for a gradient (positive is uphill).

    Uphill weakens acceleration and strengthens braking; downhill does the opposite.
    """
    pull = GRAVITY * gradient_permille / 1000
    return max(MINIMUM_RATE, acceleration - pull), max(MINIMUM_RATE, braking + pull)


def run_seconds(
    metres: float,
    speed_ms: float,
    acceleration: Optional[float] = None,
    braking: Optional[float] = None
) -> float:
    """
    Seconds to cover a distance with a top speed.

    Give acceleration if the train starts from rest and braking if it stops at the
    end. Without them it enters or leaves at full speed.
    """
    inverse = sum(1 / rate for rate in (acceleration, braking) if rate)
    if speed_ms * speed_ms * inverse / 2 <= metres:  # Reaches full speed
        return metres / speed_ms + speed_ms * inverse / 2
    return math.sqrt(2 * metres * inverse)  # Too short: peaks below full speed
