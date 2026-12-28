"""Turns held keys into cursor movement on a tick.

The engine keeps the set of keys that are currently down, because the speed
depends on the modifiers too (Shift is fine, Ctrl is fast). Arrow keys move;
every other key is only tracked so the modifiers can be read.
"""

from __future__ import annotations

from typing import Set

from .keys import DIRECTIONS

DIRECTION_SET = frozenset(DIRECTIONS)
MAX_TICK_SECONDS = 0.25


class CursorEngine:
    def __init__(self, backend, calculator, tick_hz: int = 60):
        self.backend = backend
        self.calculator = calculator
        self.tick_hz = max(1, int(tick_hz))
        self._keys: Set[str] = set()
        self._held_since = None
        self._last_tick = None
        self._residual_x = 0.0
        self._residual_y = 0.0

    @property
    def keys(self) -> Set[str]:
        return set(self._keys)

    @property
    def directions(self) -> Set[str]:
        return self._keys & DIRECTION_SET

    def press(self, key: str, now: float) -> None:
        if key in DIRECTIONS and not (self._keys & DIRECTION_SET):
            self._held_since = now
            self._last_tick = now
        self._keys.add(key)
        if self._last_tick is None:
            self._last_tick = now

    def release(self, key: str) -> None:
        self._keys.discard(key)
        if not (self._keys & DIRECTION_SET):
            self._held_since = None

    def release_all(self) -> None:
        self._keys.clear()
        self._held_since = None
        self._last_tick = None
        self._residual_x = 0.0
        self._residual_y = 0.0

    def click(self, button: str = "left") -> None:
        self.backend.click(button)

    def tick(self, now: float) -> bool:
        """Move the cursor if a direction is held. Returns True when it moved."""
        if not (self._keys & DIRECTION_SET):
            self._last_tick = now
            return False
        if self._last_tick is None:
            self._last_tick = now
        elapsed = now - self._last_tick
        self._last_tick = now
        if elapsed <= 0:
            return False
        elapsed = min(elapsed, MAX_TICK_SECONDS)

        held = 0.0 if self._held_since is None else max(0.0, now - self._held_since)
        speed, dx, dy = self.calculator.speed(self._keys, held)
        if speed <= 0.0 or (dx == 0 and dy == 0):
            return False

        distance = speed * elapsed
        self._residual_x += dx * distance
        self._residual_y += dy * distance
        step_x = int(self._residual_x)
        step_y = int(self._residual_y)
        if step_x == 0 and step_y == 0:
            return False
        self._residual_x -= step_x
        self._residual_y -= step_y
        x, y = self.backend.position()
        self.backend.move_to(x + step_x, y + step_y)
        return True
