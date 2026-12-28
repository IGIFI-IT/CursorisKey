"""The on-screen indicator that shows when keyboard cursor control is on.

Tk is used because it ships with Python on Windows and macOS. On a Linux box
without the Tk bindings the app still runs, it just has no indicator; the
caller is told so and can log it.
"""

from __future__ import annotations

import logging
import queue
from typing import Optional

LOGGER = logging.getLogger(__name__)

TITLE_TEXT = "Cursor mode ON"
HINT_TEXT = "arrows move · Space click · Shift+Space right click · Esc exit"


class Hud:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled
        self.available = False
        self._root = None
        self._frame = None
        self._queue = queue.Queue()
        self._visible = False

    def start(self) -> bool:
        if not self.enabled:
            return False
        try:
            import tkinter as tk
        except Exception as exc:  # pragma: no cover - depends on the machine
            LOGGER.warning("no Tk available, the on-screen indicator is off (%s)", exc)
            return False
        try:
            root = tk.Tk()
        except Exception as exc:  # pragma: no cover - depends on the machine
            LOGGER.warning("could not open the indicator window (%s)", exc)
            return False

        root.title("CursorisKey")
        try:
            root.overrideredirect(True)
        except Exception:
            pass
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass
        try:
            root.attributes("-alpha", 0.88)
        except Exception:
            pass
        root.configure(bg="#111111")

        frame = tk.Frame(root, bg="#111111", padx=14, pady=8)
        frame.pack()
        title = tk.Label(
            frame,
            text=TITLE_TEXT,
            fg="#ffffff",
            bg="#111111",
            font=("Helvetica", 13, "bold"),
        )
        title.pack()
        hint = tk.Label(frame, text=HINT_TEXT, fg="#b9b9b9", bg="#111111", font=("Helvetica", 9))
        hint.pack()

        root.update_idletasks()
        width = root.winfo_reqwidth()
        height = root.winfo_reqheight()
        screen_w = root.winfo_screenwidth()
        screen_h = root.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, screen_h - height - 80)
        try:
            root.geometry("%dx%d+%d+%d" % (width, height, x, y))
        except Exception:
            pass
        root.withdraw()

        self._root = root
        self._frame = frame
        self.available = True
        root.after(40, self._drain)
        return True

    def set_active(self, active: bool) -> None:
        if not self.available:
            return
        self._queue.put(bool(active))

    def _drain(self) -> None:
        if self._root is None:
            return
        try:
            while True:
                active = self._queue.get_nowait()
                self._apply(active)
        except queue.Empty:
            pass
        try:
            self._root.after(40, self._drain)
        except Exception:  # pragma: no cover - window closed
            pass

    def _apply(self, active: bool) -> None:
        if self._root is None or active == self._visible:
            return
        self._visible = active
        try:
            if active:
                self._root.deiconify()
                self._root.attributes("-topmost", True)
            else:
                self._root.withdraw()
        except Exception:  # pragma: no cover - window closed
            pass

    @property
    def root(self):
        return self._root

    def run(self) -> None:
        if self.available and self._root is not None:
            self._root.mainloop()

    def stop(self) -> None:
        root = self._root
        self._root = None
        self.available = False
        if root is not None:
            try:
                root.after(0, root.destroy)
            except Exception:
                pass
