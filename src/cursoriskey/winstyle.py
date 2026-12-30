"""Apply the Windows window styles from winwindow.py to a live Tk window."""

from __future__ import annotations

import logging
import sys

LOGGER = logging.getLogger(__name__)

GWL_EXSTYLE = -20


def _handle(window):
    """The native window the shell sees for a Tk toplevel.

    Tk puts its own window inside a wrapper window, and winfo_id() is the inner
    one. The taskbar, Alt+Tab and the extended styles that control them belong
    to the wrapper, so styling the inner window changes nothing that shows.
    """
    try:
        handle = int(window.winfo_id())
    except Exception:
        return None
    try:
        import ctypes

        user32 = ctypes.WinDLL("user32")
        # Typed, or a 64-bit handle is truncated to 32 bits and the style is
        # written to a window that does not exist.
        user32.GetParent.restype = ctypes.c_void_p
        user32.GetParent.argtypes = [ctypes.c_void_p]
        parent = user32.GetParent(ctypes.c_void_p(handle))
        return int(parent) if parent else handle
    except Exception:
        return handle


def apply_style(window, transform) -> bool:
    """Rewrite the window's extended style with ``transform``.

    Returns False on anything that is not Windows, or when the platform call
    fails; the window keeps working either way.
    """
    if not sys.platform.startswith("win"):
        return False
    handle = _handle(window)
    if not handle:
        return False
    try:
        import ctypes

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        # The Ptr forms are the 64-bit ones; the plain forms truncate handles.
        user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        current = int(user32.GetWindowLongPtrW(ctypes.c_void_p(handle), GWL_EXSTYLE))
        wanted = transform(current)
        if wanted == current:
            return True
        user32.SetWindowLongPtrW(ctypes.c_void_p(handle), GWL_EXSTYLE, wanted)
        return True
    except Exception as exc:  # pragma: no cover - Windows only
        LOGGER.info("could not change the window style: %s", exc)
        return False


def _show(window, command: int) -> bool:
    if not sys.platform.startswith("win"):
        return False
    try:
        import ctypes

        user32 = ctypes.WinDLL("user32")
        user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        handle = _handle(window)
        user32.ShowWindow(handle, command)
        if command == 9:
            dwm = ctypes.WinDLL("dwmapi")  # rounded corners on Windows 11
            dwm.DwmSetWindowAttribute(ctypes.c_void_p(handle), 33, ctypes.byref(ctypes.c_int(2)), 4)
        return True
    except Exception:
        LOGGER.info("could not change the window state", exc_info=True)
        return False


def minimise(window) -> bool:
    return _show(window, 6)


def restore(window) -> bool:
    return _show(window, 9)
