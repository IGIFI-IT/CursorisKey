"""Global keyboard listener built on pynput, plus key-name translation."""

from __future__ import annotations

import sys
from typing import Callable, Optional

MODIFIER_NAMES = {
    "shift": "shift",
    "shift_l": "shift",
    "shift_r": "shift",
    "ctrl": "ctrl",
    "ctrl_l": "ctrl",
    "ctrl_r": "ctrl",
    "alt": "alt",
    "alt_l": "alt",
    "alt_r": "alt",
    "alt_gr": "alt",
    "cmd": "cmd",
    "cmd_l": "cmd",
    "cmd_r": "cmd",
}

PLAIN_NAMES = {
    "esc": "esc",
    "space": "space",
    "enter": "enter",
    "tab": "tab",
    "backspace": "backspace",
    "delete": "delete",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "home": "home",
    "end": "end",
    "page_up": "pageup",
    "page_down": "pagedown",
}


def key_name(key) -> Optional[str]:
    """Translate a pynput key object into the canonical name used here."""
    name = getattr(key, "name", None)
    if name:
        if name in MODIFIER_NAMES:
            return MODIFIER_NAMES[name]
        if name in PLAIN_NAMES:
            return PLAIN_NAMES[name]
        return name
    # On Windows Ctrl+B arrives as the control character "\x02", and another
    # layout gives another letter: the virtual key code names the key itself.
    vk = getattr(key, "vk", None)
    if sys.platform.startswith("win") and vk and (0x30 <= vk <= 0x39 or 0x41 <= vk <= 0x5A):
        return chr(vk).lower()
    char = getattr(key, "char", None)
    if char:
        if 1 <= ord(char) <= 26:
            return chr(ord(char) + 96)
        return char.lower()
    return None


def create_listener(on_press: Callable[[str], None], on_release: Callable[[str], None]):
    """Start a global listener that reports canonical key names."""
    from pynput import keyboard

    def handle_press(key):
        name = key_name(key)
        if name is not None:
            on_press(name)

    def handle_release(key):
        name = key_name(key)
        if name is not None:
            on_release(name)

    listener = keyboard.Listener(on_press=handle_press, on_release=handle_release)
    listener.daemon = True
    listener.start()
    return listener
