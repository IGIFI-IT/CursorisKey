"""Key and combo parsing shared by the hotkey matcher and the click bindings.

Everything here works on plain lower-case strings such as ``"ctrl"``, ``"alt"``,
``"up"`` or ``"space"`` so that the core logic can be tested without a display.
"""

from __future__ import annotations

from typing import Iterable, List, Sequence

MODIFIER_ALIASES = {
    "ctrl": "ctrl",
    "control": "ctrl",
    "ctl": "ctrl",
    "alt": "alt",
    "option": "alt",
    "opt": "alt",
    "shift": "shift",
    "cmd": "cmd",
    "command": "cmd",
    "win": "cmd",
    "super": "cmd",
    "meta": "cmd",
}

KEY_ALIASES = {
    "esc": "esc",
    "escape": "esc",
    "space": "space",
    "spacebar": "space",
    "enter": "enter",
    "return": "enter",
    "tab": "tab",
    "backspace": "backspace",
    "delete": "delete",
    "del": "delete",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "pageup": "pageup",
    "pagedown": "pagedown",
    "home": "home",
    "end": "end",
}

DIRECTIONS = ("up", "down", "left", "right")


def normalize(name: str) -> str:
    """Return the canonical name for a single key."""
    text = str(name).strip().lower().strip("<>")
    if text in MODIFIER_ALIASES:
        return MODIFIER_ALIASES[text]
    # Tk reports the left and right halves of a modifier as separate keysyms
    # (Control_L, Shift_R, Alt_L); they all mean the same modifier here.
    if text == "alt_gr":
        return "alt"
    for suffix in ("_l", "_r"):
        if text.endswith(suffix) and text[:-2] in MODIFIER_ALIASES:
            return MODIFIER_ALIASES[text[:-2]]
    if text in KEY_ALIASES:
        return KEY_ALIASES[text]
    return text


def split_combo(combo: str) -> List[str]:
    """Split ``"<ctrl>+<alt>+space"`` into ordered, canonical key names."""
    if combo is None:
        raise ValueError("combo is required")
    raw = str(combo).replace(" ", "")
    if not raw:
        raise ValueError("combo is empty")
    parts = [normalize(part) for part in raw.split("+")]
    parts = [part for part in parts if part]
    if not parts:
        raise ValueError("combo is empty")
    return parts


def parse_combo(combo: str) -> frozenset:
    """Return the set of keys that must all be held for ``combo`` to fire."""
    return frozenset(split_combo(combo))


def combo_main_key(combo: str) -> str:
    """Return the key that has to be pressed last (the non-modifier end)."""
    return split_combo(combo)[-1]


def as_combo_list(value) -> List[str]:
    """Accept a single combo or a list of combos and return a list."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, Sequence):
        return [str(item) for item in value]
    return [str(value)]


class Binding:
    """One action bound to one combo of keys."""

    __slots__ = ("action", "keys", "main", "combo")

    def __init__(self, action: str, combo: str):
        self.action = action
        self.combo = combo
        self.keys = parse_combo(combo)
        self.main = combo_main_key(combo)

    def matches(self, key: str, pressed: Iterable[str]) -> bool:
        return self.main == key and self.keys <= set(pressed)

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return "Binding(action=%r, combo=%r)" % (self.action, self.combo)


class BindingTable:
    """A set of bindings that resolves a key press to at most one action.

    The most specific binding wins, so ``shift+space`` (right click) takes
    priority over ``space`` (left click) while shift is held.
    """

    def __init__(self, mapping):
        self._bindings = []
        for action, value in mapping.items():
            for combo in as_combo_list(value):
                self._bindings.append(Binding(action, combo))
        self._bindings.sort(key=lambda binding: len(binding.keys), reverse=True)

    @property
    def bindings(self):
        return tuple(self._bindings)

    def lookup(self, key: str, pressed: Iterable[str]) -> str | None:
        pressed_set = set(pressed)
        for binding in self._bindings:
            if binding.matches(key, pressed_set):
                return binding.action
        return None


MAX_COMBO_PARTS = 3
MODIFIER_ORDER = ("ctrl", "alt", "shift", "cmd")


def compose_combo(modifiers: Iterable[str], key: str) -> str:
    """Build a canonical combo from the modifiers held and the key pressed.

    ``({"ctrl"}, "F")`` becomes ``"ctrl+f"``; the modifiers always come out in
    the same order so two users pressing the same thing save the same combo.
    """
    held = {normalize(m) for m in modifiers}
    held = {m for m in held if m in MODIFIER_ALIASES.values()}
    name = normalize(key)
    if not name:
        raise ValueError("no key")
    if name in MODIFIER_ALIASES.values():
        raise ValueError("that key is a modifier on its own")
    parts = [m for m in MODIFIER_ORDER if m in held] + [name]
    return "+".join(parts)


def combo_problem(combo: str, reserved: Iterable[str] = ()) -> str:
    """Return a short reason this combo cannot be the activation shortcut."""
    try:
        parts = split_combo(combo)
    except ValueError:
        return "press a key"
    if len(parts) > MAX_COMBO_PARTS:
        return "use at most three keys"
    if all(part in MODIFIER_ALIASES.values() for part in parts):
        return "add a normal key after the modifiers"
    if len(set(parts)) != len(parts):
        return "that key is repeated"
    for other in reserved:
        try:
            if set(split_combo(other)) == set(parts):
                return "that is already the quit shortcut"
        except ValueError:
            continue
    return ""
