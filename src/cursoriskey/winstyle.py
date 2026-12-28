"""Apply the Windows window styles from winwindow.py to a live Tk window."""

from __future__ import annotations

import logging
import sys

LOGGER = logging.getLogger(__name__)

GWL_EXSTYLE = -20


def _handle(window):
    """The native window handle behind a Tk toplevel."""
    try:
        return int(window.winfo_id())
    except Exception:
        return None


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
        current = user32.GetWindowLongW(handle, GWL_EXSTYLE)
        wanted = transform(current)
        if wanted == current:
            return True
        user32.SetWindowLongW(handle, GWL_EXSTYLE, wanted)
        # The shell only picks up the change when the window is hidden again.
        window.withdraw()
        window.deiconify()
        return True
    except Exception as exc:  # pragma: no cover - Windows only
        LOGGER.info("could not change the window style: %s", exc)
        return False
