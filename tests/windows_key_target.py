"""A plain window that records the keys it receives, for the Windows checks.

    python tests/windows_key_target.py LOGFILE

Each key it gets is appended to LOGFILE on its own line. The window title is
fixed so the check can find it.
"""

from __future__ import annotations

import sys
import tkinter as tk

TITLE = "CursorisKey key target"


def main() -> int:
    log_path = sys.argv[1]
    root = tk.Tk()
    root.title(TITLE)
    root.geometry("320x160+40+40")
    label = tk.Label(root, text="type here", font=("Segoe UI", 11))
    label.pack(expand=True)

    def record(event) -> None:
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write("%s\n" % (event.keysym,))
            handle.flush()

    root.bind("<KeyPress>", record)
    root.after(60000, root.destroy)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
