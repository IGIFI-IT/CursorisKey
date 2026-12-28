"""A window that records the keys it receives (used by scripts/e2e_suppression.sh)."""

import sys
import tkinter as tk


def main() -> int:
    log_path = sys.argv[1]
    log = open(log_path, "a", buffering=1, encoding="utf-8")
    root = tk.Tk()
    root.title("CursorisKey test target")
    root.geometry("420x160+700+520")
    tk.Label(root, text="type here", font=("Helvetica", 12)).pack(pady=40)

    def record(event):
        log.write("%s\n" % event.keysym)

    root.bind("<Key>", record)
    root.after(300, root.focus_force)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
