"""One running copy: a second launch asks the first to show its window."""

from __future__ import annotations

import sys


def claim():
    """Return ``None`` if already running, else a "show yourself?" check."""
    if not sys.platform.startswith("win"):
        return lambda: False
    import ctypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateEventW.restype = ctypes.c_void_p
    kernel.SetEvent.argtypes = [ctypes.c_void_p]
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    event = kernel.CreateEventW(None, False, False, "Local\\CursorisKey.show")
    if event and ctypes.get_last_error() == 183:  # already exists
        kernel.SetEvent(event)
        return None
    return lambda: bool(event) and kernel.WaitForSingleObject(event, 0) == 0
