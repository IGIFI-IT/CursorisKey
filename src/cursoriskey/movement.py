"""Cursor speed maths: base speed, fine/fast modifiers, acceleration.

Speeds are in pixels per second so the result does not depend on the tick
rate. A diagonal move is scaled by 1/sqrt(2) per axis so it is not faster
than a straight move.
"""

from __future__ import annotations

import math

ACCEL_RAMP_SECONDS = 1.5
DIAGONAL_SCALE = 1.0 / math.sqrt(2.0)


def direction_vector(pressed) -> tuple:
    """Return (dx, dy) in {-1, 0, 1} for the arrow keys currently held."""
    pressed = set(pressed)
    dx = int("right" in pressed) - int("left" in pressed)
    dy = int("down" in pressed) - int("up" in pressed)
    return dx, dy


class StepCalculator:
    """Turn the held keys and how long they were held into a speed."""

    def __init__(self, config):
        self.config = config

    def speed(self, pressed, held_seconds: float = 0.0) -> tuple:
        """Return (pixels_per_second, dx, dy)."""
        dx, dy = direction_vector(pressed)
        if dx == 0 and dy == 0:
            return 0.0, 0, 0

        pressed = set(pressed)
        config = self.config
        if "ctrl" in pressed:
            base = float(config.fast_speed)
        elif "shift" in pressed:
            base = float(config.fine_speed)
        else:
            base = float(config.speed)

        multiplier = 1.0
        holding = max(0.0, float(held_seconds))
        if (
            getattr(config, "acceleration", True)
            and not ({"ctrl", "shift"} & pressed)
            and holding > float(config.acceleration_delay)
        ):
            top = max(1.0, float(config.acceleration_max_multiplier))
            ramp = (top - 1.0) / ACCEL_RAMP_SECONDS
            multiplier = min(top, 1.0 + (holding - float(config.acceleration_delay)) * ramp)

        speed = base * multiplier
        if dx and dy:
            speed *= DIAGONAL_SCALE
        return speed, dx, dy
