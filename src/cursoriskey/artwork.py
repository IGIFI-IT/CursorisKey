"""The app's own artwork, loaded once and kept alive for Tk."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

_cache = {}


def asset_path(name: str) -> Optional[Path]:
    """Where an asset lives, in the source tree or inside a frozen build."""
    if getattr(sys, "frozen", False):  # PyInstaller one-file build
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "cursoriskey" / "assets"
    else:
        base = Path(__file__).resolve().parent / "assets"
    path = base / name
    return path if path.exists() else None


def photo(name: str = "icon.png", shrink: int = 1, master=None):
    """A Tk image for the artwork, or None when Tk is not there.

    Tk drops an image that nothing references, so the result is cached for as
    long as the process runs. The cache is kept per Tcl interpreter: an image
    made under one window cannot be used under another, which is what happens
    when the tests open and close windows in turn.
    """
    if master is None:
        import tkinter as tk

        master = getattr(tk, "_default_root", None)
    if master is None:
        return None
    try:
        interp = master.tk.interpaddr()
    except Exception:
        return None
    key = (interp, name, shrink)
    if key in _cache:
        return _cache[key]
    path = asset_path(name)
    if path is None:
        return None
    try:
        import tkinter as tk

        image = tk.PhotoImage(file=str(path), master=master)
        if shrink > 1:
            image = image.subsample(shrink, shrink)
    except Exception:
        return None
    _cache[key] = image
    return image
