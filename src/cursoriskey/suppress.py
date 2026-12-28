"""Swallow the keys the mode uses so they do not reach the app in focus.

While keyboard cursor control is on, the arrow keys would otherwise scroll the
page or move the caret in whatever window has focus. Each platform has its own
way of intercepting a key before the focused window sees it:

* Linux/X11  - grab the keys on the root window (``XGrabKey``)
* Windows    - a low-level keyboard hook (``WH_KEYBOARD_LL``)
* macOS      - a ``CGEventTap`` (needs the Accessibility permission)

Every implementation is optional. When one cannot start, the app keeps working
and says so; the config option ``suppress_keys`` turns the whole thing off.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from typing import Iterable, Optional, Set, Tuple

from .keys import DIRECTIONS, as_combo_list, normalize

LOGGER = logging.getLogger(__name__)

MODIFIERS = {"shift", "ctrl", "alt", "cmd"}


def suppression_keys(config) -> Set[str]:
    """The keys to swallow while the mode is on."""
    keys = set(DIRECTIONS)
    keys.add(normalize(config.exit_key))
    for combo in as_combo_list(config.left_click) + as_combo_list(config.right_click):
        parts = [normalize(part) for part in str(combo).replace(" ", "").split("+") if part]
        if parts:
            keys.add(parts[-1])
    return keys - MODIFIERS


def is_wayland() -> bool:
    import os

    return bool(os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"


def has_x11_display() -> bool:
    import os

    return bool(os.environ.get("DISPLAY"))


class Suppressor:
    """The do-nothing suppressor used when a platform has none."""

    name = "none"

    def __init__(self) -> None:
        self.active = False
        self.keys: Set[str] = set()
        self._running = False

    @property
    def available(self) -> bool:
        return False

    def start(self, keys: Iterable[str]) -> bool:
        self.keys = set(keys)
        return False

    def set_active(self, active: bool) -> None:
        self.active = bool(active)

    def stop(self) -> None:
        self._running = False


class X11Suppressor(Suppressor):
    name = "x11-grab"

    def __init__(self) -> None:
        super().__init__()
        self._display = None
        self._root = None
        self._keycodes = []
        self._thread = None
        self._lock = threading.Lock()

    @property
    def available(self) -> bool:
        return self._display is not None

    def start(self, keys: Iterable[str]) -> bool:
        try:
            from Xlib import X, XK
            from Xlib import display as xdisplay
        except Exception as exc:  # pragma: no cover - depends on the machine
            LOGGER.info("key suppression is off: python-xlib is missing (%s)", exc)
            return False
        try:
            self._display = xdisplay.Display()
            self._root = self._display.screen().root
        except Exception as exc:
            LOGGER.info("key suppression is off: no X display (%s)", exc)
            self._display = None
            return False

        self._X = X
        for name in keys:
            keysym = XK.string_to_keysym(KEYSYMS.get(name, name))
            if not keysym:
                continue
            code = self._display.keysym_to_keycode(keysym)
            if code:
                self._keycodes.append(code)
        self._running = True
        self._thread = threading.Thread(target=self._read_loop, name="cursoriskey-grab", daemon=True)
        self._thread.start()
        return bool(self._keycodes)

    def set_active(self, active: bool) -> None:
        super().set_active(active)
        if self._display is None:
            return
        X = self._X
        with self._lock:
            for code in self._keycodes:
                try:
                    if active:
                        self._root.grab_key(code, X.AnyModifier, True, X.GrabModeAsync, X.GrabModeAsync)
                    else:
                        self._root.ungrab_key(code, X.AnyModifier)
                except Exception as exc:  # pragma: no cover - X server race
                    LOGGER.debug("grab failed for keycode %s: %s", code, exc)
            try:
                self._display.sync()
            except Exception:
                pass

    def _read_loop(self) -> None:
        # Grabbed keys are delivered to us; read and drop them so the queue
        # does not grow while the mode is on.
        while self._running and self._display is not None:
            try:
                with self._lock:
                    while self._display.pending_events():
                        self._display.next_event()
            except Exception:  # pragma: no cover - connection closed
                break
            time.sleep(0.02)

    def stop(self) -> None:
        if self._display is not None:
            self.set_active(False)
            self._running = False
            try:
                self._display.close()
            except Exception:
                pass
            self._display = None


KEYSYMS = {
    "up": "Up",
    "down": "Down",
    "left": "Left",
    "right": "Right",
    "space": "space",
    "enter": "Return",
    "esc": "Escape",
    "tab": "Tab",
    "backspace": "BackSpace",
    "delete": "Delete",
    "home": "Home",
    "end": "End",
    "pageup": "Prior",
    "pagedown": "Next",
}


def should_swallow(active: bool, message: int, vk: Optional[int], keys: Set[int],
                   keydown_messages: Tuple[int, ...] = (0x0100, 0x0104)) -> bool:
    """Whether the app should eat this key press.

    Kept separate from the hook itself so the answer can be tested without
    Windows, and so a mistake here can never be hidden inside a callback.
    """
    if not active or vk is None:
        return False
    return message in keydown_messages and vk in keys


class WindowsSuppressor(Suppressor):
    name = "windows-hook"

    VK = {
        "up": 0x26,
        "down": 0x28,
        "left": 0x25,
        "right": 0x27,
        "space": 0x20,
        "enter": 0x0D,
        "esc": 0x1B,
        "tab": 0x09,
        "backspace": 0x08,
        "delete": 0x2E,
        "home": 0x24,
        "end": 0x23,
        "pageup": 0x21,
        "pagedown": 0x22,
    }

    WH_KEYBOARD_LL = 13
    WM_KEYDOWN = 0x0100
    WM_SYSKEYDOWN = 0x0104

    def __init__(self) -> None:
        super().__init__()
        self._user32 = None
        self._hook = None
        self._proc = None
        self._thread = None
        self._vks: Set[int] = set()

    @property
    def available(self) -> bool:
        return self._hook is not None

    def start(self, keys: Iterable[str]) -> bool:
        try:
            import ctypes
            from ctypes import wintypes
        except Exception:  # pragma: no cover - not on Windows
            return False
        self._ctypes = ctypes
        self._wintypes = wintypes
        self._vks = {self.VK[name] for name in keys if name in self.VK}
        if not self._vks:
            return False
        try:
            user32 = ctypes.WinDLL("user32", use_last_error=True)
        except Exception as exc:  # pragma: no cover - not on Windows
            LOGGER.info("key suppression is off: %s", exc)
            return False
        self._user32 = user32

        class KBDLLHOOKSTRUCT(ctypes.Structure):
            _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                        ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                        ("dwExtraInfo", ctypes.c_void_p)]

        # Every one of these must be typed, or ctypes guesses. Guessing is what
        # broke the keyboard: CallNextHookEx got a 64-bit pointer as a plain
        # int, raised OverflowError inside the hook, and the hook then returned
        # zero, which tells Windows to throw the key away. Typing them keeps the
        # pointer whole and lets the key through.
        user32.SetWindowsHookExW.restype = ctypes.c_void_p
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
        user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]

        hook_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

        def hook(code, wparam, lparam):
            # A hook that raises is a hook that eats the keyboard: Windows treats
            # a zero return as "swallow this key". Whatever happens, this one
            # passes the key on.
            try:
                vk = None
                if code == 0:
                    info = ctypes.cast(ctypes.c_void_p(lparam), ctypes.POINTER(KBDLLHOOKSTRUCT))
                    vk = int(info.contents.vkCode)
                if should_swallow(bool(self.active), int(wparam), vk, self._vks,
                                  (self.WM_KEYDOWN, self.WM_SYSKEYDOWN)):
                    return 1
            except Exception:
                LOGGER.exception("the keyboard hook failed; the key goes through")
            return user32.CallNextHookEx(self._hook, code, wparam, lparam)

        self._proc = hook_type(hook)
        self._hook = user32.SetWindowsHookExW(self.WH_KEYBOARD_LL, self._proc, None, 0)
        if not self._hook:
            LOGGER.info("key suppression is off: the keyboard hook was refused")
            return False
        self._running = True
        self._thread = threading.Thread(target=self._message_loop, name="cursoriskey-hook", daemon=True)
        self._thread.start()
        return True

    def _message_loop(self) -> None:  # pragma: no cover - Windows only
        msg = self._wintypes.MSG()
        while self._running and self._hook:
            result = self._user32.GetMessageW(self._ctypes.byref(msg), None, 0, 0)
            if result in (0, -1):
                break
            self._user32.TranslateMessage(self._ctypes.byref(msg))
            self._user32.DispatchMessageW(self._ctypes.byref(msg))

    def stop(self) -> None:
        self._running = False
        if self._hook and self._user32 is not None:  # pragma: no cover - Windows only
            try:
                self._user32.UnhookWindowsHookEx(self._hook)
            except Exception:
                pass
        self._hook = None


class MacSuppressor(Suppressor):
    name = "macos-eventtap"

    KEYCODES = {
        "up": 126,
        "down": 125,
        "left": 123,
        "right": 124,
        "space": 49,
        "enter": 36,
        "esc": 53,
        "tab": 48,
        "backspace": 51,
        "delete": 117,
        "home": 115,
        "end": 119,
        "pageup": 116,
        "pagedown": 121,
    }

    def __init__(self) -> None:
        super().__init__()
        self._tap = None
        self._runloop = None
        self._codes: Set[int] = set()
        self._thread = None
        self._core = None

    @property
    def available(self) -> bool:
        return self._tap is not None

    def start(self, keys: Iterable[str]) -> bool:  # pragma: no cover - macOS only
        try:
            import ctypes
            import ctypes.util
        except Exception:
            return False
        self._codes = {self.KEYCODES[name] for name in keys if name in self.KEYCODES}
        if not self._codes:
            return False
        path = ctypes.util.find_library("ApplicationServices")
        if not path:
            return False
        try:
            core = ctypes.cdll.LoadLibrary(path)
        except Exception as exc:
            LOGGER.info("key suppression is off: %s", exc)
            return False
        self._core = core
        cg = ctypes.c_void_p

        callback_type = ctypes.CFUNCTYPE(cg, cg, ctypes.c_uint32, cg, cg)

        def callback(proxy, event_type, event, user_info):
            if self.active:
                try:
                    keycode = core.CGEventGetIntegerValueField(event, 9)  # kCGKeyboardEventKeycode
                except Exception:
                    keycode = None
                if keycode in self._codes:
                    return None  # swallow the event
            return event

        self._callback = callback_type(callback)
        mask = (1 << 10) | (1 << 11)  # key down | key up
        try:
            tap = core.CGEventTapCreate(0, 1, 0, mask, self._callback, None)
        except Exception as exc:
            LOGGER.info("key suppression is off: %s", exc)
            return False
        if not tap:
            LOGGER.info(
                "key suppression is off: macOS refused the event tap "
                "(grant Accessibility permission to the app)"
            )
            return False
        self._tap = tap
        try:
            source = core.CFMachPortCreateRunLoopSource(None, tap, 0)
            self._runloop = core.CFRunLoopGetCurrent()
            core.CFRunLoopAddSource(self._runloop, source, core.kCFRunLoopCommonModes)
        except Exception as exc:  # pragma: no cover - macOS only
            LOGGER.info("key suppression is off: %s", exc)
            self._tap = None
            return False
        self._running = True
        self._thread = threading.Thread(target=self._run, name="cursoriskey-tap", daemon=True)
        self._thread.start()
        return True

    def _run(self) -> None:  # pragma: no cover - macOS only
        try:
            self._core.CFRunLoopRun()
        except Exception:
            pass

    def stop(self) -> None:
        self._running = False
        if self._runloop and self._core is not None:  # pragma: no cover - macOS only
            try:
                self._core.CFRunLoopStop(self._runloop)
            except Exception:
                pass
        self._tap = None


def create_suppressor(platform: str | None = None) -> Suppressor:
    platform = sys.platform if platform is None else platform
    if platform.startswith("win"):
        return WindowsSuppressor()
    if platform == "darwin":
        return MacSuppressor()
    if platform.startswith("linux"):
        return X11Suppressor()
    return Suppressor()
