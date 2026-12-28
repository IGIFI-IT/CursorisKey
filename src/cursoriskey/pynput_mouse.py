"""Real mouse backend built on pynput. Imported only when a display exists."""

from __future__ import annotations

from typing import Tuple


class PynputMouseBackend:
    def __init__(self):
        from pynput.mouse import Button, Controller  # imported lazily on purpose

        self._controller = Controller()
        self._buttons = {"left": Button.left, "right": Button.right}

    def position(self) -> Tuple[int, int]:
        x, y = self._controller.position
        return int(x), int(y)

    def move_to(self, x: int, y: int) -> None:
        self._controller.position = (int(x), int(y))

    def click(self, button: str = "left") -> None:
        if button not in self._buttons:
            raise ValueError("unknown mouse button %r" % (button,))
        self._controller.click(self._buttons[button])


def create_backend():
    return PynputMouseBackend()
