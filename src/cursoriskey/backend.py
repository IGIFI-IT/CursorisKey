"""The mouse backend: one small interface plus an in-memory fake for tests."""

from __future__ import annotations

from typing import List, Tuple

BUTTONS = ("left", "right")


class FakeMouseBackend:
    """Records calls instead of touching a real cursor."""

    def __init__(self, position: Tuple[int, int] = (0, 0)):
        self._position = (int(position[0]), int(position[1]))
        self.moves: List[Tuple[int, int]] = []
        self.clicks: List[str] = []

    def position(self) -> Tuple[int, int]:
        return self._position

    def move_to(self, x: int, y: int) -> None:
        self._position = (int(x), int(y))
        self.moves.append(self._position)

    def click(self, button: str = "left") -> None:
        if button not in BUTTONS:
            raise ValueError("unknown mouse button %r" % (button,))
        self.clicks.append(button)
