"""The platform-independent state machine.

``Session`` receives key names in, and drives the cursor engine out. It knows
nothing about pynput, Tk or the operating system, which is what makes the
whole control path testable without a display.
"""

from __future__ import annotations

import time
from typing import Callable, Optional, Set

from .engine import CursorEngine
from .hotkey import ComboLatch
from .movement import StepCalculator
from .keys import DIRECTIONS, BindingTable, as_combo_list, normalize


class Session:
    def __init__(
        self,
        engine: CursorEngine,
        config,
        clock: Callable[[], float] = time.monotonic,
        on_mode_change: Optional[Callable[[bool], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
    ):
        self.engine = engine
        self.config = config
        self.clock = clock
        self.on_mode_change = on_mode_change
        self.on_quit = on_quit

        self._toggle = ComboLatch(config.toggle_hotkey)
        self._quit = ComboLatch(config.quit_hotkey)
        self._bindings = BindingTable(
            {"left_click": config.left_click, "right_click": config.right_click}
        )
        self._exit_keys = {normalize(combo) for combo in as_combo_list(config.exit_key)}
        self._pressed: Set[str] = set()
        self.active = False
        self._quit_requested = False

    def apply_config(self, config) -> None:
        """Rebuild the hotkeys and bindings after the config changed."""
        was_active = self.active
        if was_active:
            self.set_active(False)
        self.config = config
        self._toggle = ComboLatch(config.toggle_hotkey)
        self._quit = ComboLatch(config.quit_hotkey)
        self._bindings = BindingTable(
            {"left_click": config.left_click, "right_click": config.right_click}
        )
        self._exit_keys = {normalize(combo) for combo in as_combo_list(config.exit_key)}
        self.engine.calculator = StepCalculator(config)
        # A settings change must not switch the mode off behind the user's
        # back: dragging the speed slider would stop the arrows from moving
        # the pointer, which looks exactly like a broken keyboard.
        if was_active:
            self.set_active(True)
        self.engine.tick_hz = max(1, int(config.tick_hz))
        if was_active:
            self.set_active(True)

    @property
    def pressed(self) -> Set[str]:
        return set(self._pressed)

    @property
    def quit_requested(self) -> bool:
        return self._quit_requested

    def press(self, key: str, now: Optional[float] = None) -> None:
        now = self.clock() if now is None else now
        key = normalize(key)
        if key in self._pressed:  # ignore key auto-repeat
            return
        self._pressed.add(key)

        if self._quit.feed(self._pressed):
            self._quit_requested = True
            if self.on_quit is not None:
                self.on_quit()
            return

        if self._toggle.feed(self._pressed):
            self.set_active(not self.active, now)
            return

        if not self.active:
            return

        # Track every key while the mode is on: the engine reads the modifiers.
        self.engine.press(key, now)

        if key in DIRECTIONS:
            return

        if key in self._exit_keys:
            self.set_active(False, now)
            return

        action = self._bindings.lookup(key, self._pressed)
        if action == "left_click":
            self.engine.click("left")
        elif action == "right_click":
            self.engine.click("right")

    def release(self, key: str) -> None:
        key = normalize(key)
        self._pressed.discard(key)
        # Re-arm the latches once the combos are no longer held.
        self._toggle.feed(self._pressed)
        self._quit.feed(self._pressed)
        if self.active:
            self.engine.release(key)

    def set_active(self, active: bool, now: Optional[float] = None) -> None:
        active = bool(active)
        if active == self.active:
            return
        self.active = active
        self.engine.release_all()
        if self.on_mode_change is not None:
            self.on_mode_change(active)

    def toggle(self, now: Optional[float] = None) -> None:
        self.set_active(not self.active, now)

    def tick(self, now: Optional[float] = None) -> bool:
        now = self.clock() if now is None else now
        if not self.active:
            return False
        return self.engine.tick(now)
