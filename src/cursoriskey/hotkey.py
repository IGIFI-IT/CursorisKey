"""Rising-edge matching for global hotkey combos.

The matcher is fed the current set of pressed keys and reports ``True`` once
when the combo becomes complete, so holding the keys down fires only once.
"""

from __future__ import annotations

from typing import Iterable

from .keys import combo_main_key, parse_combo


class ComboMatcher:
    def __init__(self, combo: str):
        self.combo = combo
        self.keys = parse_combo(combo)
        self.main = combo_main_key(combo)

    def matches(self, pressed: Iterable[str]) -> bool:
        return self.keys <= set(pressed)

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return "ComboMatcher(%r)" % (self.combo,)


class ComboLatch:
    """A matcher that fires once per hold and re-arms when the combo breaks."""

    def __init__(self, combo: str):
        self.matcher = ComboMatcher(combo)
        self._armed = True

    @property
    def combo(self) -> str:
        return self.matcher.combo

    def feed(self, pressed: Iterable[str], key: str | None = None) -> bool:
        pressed_set = set(pressed)
        if not self.matcher.matches(pressed_set):
            self._armed = True
            return False
        if self._armed:
            self._armed = False
            # Modifiers first: Shift then A fires, A then Shift does not.
            return key is None or key == self.matcher.main
        return False
