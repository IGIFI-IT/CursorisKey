"""Tk windows: the small control window, the indicator and the settings form.

Tk runs on the main thread; the keyboard listener calls into this module from
another thread, so everything that crosses that boundary goes through a queue
that Tk drains on its own thread.
"""

from __future__ import annotations

import logging
import queue
from typing import Callable, Optional

from .config import Config, config_path, save
from .keys import as_combo_list

LOGGER = logging.getLogger(__name__)

TITLE = "CursorisKey"
HINT = "arrows move · Space click · Shift+Space right click · Esc exit"

NUMBER_FIELDS = (
    ("speed", "Normal speed (px/s)"),
    ("fine_speed", "Fine speed, Shift (px/s)"),
    ("fast_speed", "Fast speed, Ctrl (px/s)"),
    ("tick_hz", "Updates per second"),
    ("acceleration_delay", "Acceleration delay (s)"),
    ("acceleration_max_multiplier", "Acceleration limit (x)"),
)

TEXT_FIELDS = (
    ("toggle_hotkey", "Shortcut that turns the mode on and off"),
    ("quit_hotkey", "Shortcut that quits the app"),
    ("exit_key", "Key that leaves the mode"),
    ("left_click", "Left click keys (comma separated)"),
    ("right_click", "Right click keys (comma separated)"),
)

CHECK_FIELDS = (
    ("acceleration", "Speed up while an arrow is held"),
    ("show_hud", "Show the on-screen indicator"),
    ("suppress_keys", "Keep the arrow keys from reaching other apps"),
)


class Ui:
    """The control window, the indicator and the settings window."""

    def __init__(
        self,
        config: Config,
        session,
        on_apply: Optional[Callable[[Config], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
        path=None,
    ):
        self.config = config
        self.path = path
        self.session = session
        self.on_apply = on_apply
        self.on_quit = on_quit
        self._root = None
        self._hud = None
        self._hud_label = None
        self._settings = None
        self._hud_size = (200, 60)
        self._status_var = None
        self._hint_var = None
        self._queue: "queue.Queue" = queue.Queue()
        self.available = False
        self._active = False

    # -- lifecycle ---------------------------------------------------------
    def start(self) -> bool:
        try:
            import tkinter as tk
        except Exception as exc:  # pragma: no cover - depends on the machine
            LOGGER.warning("no Tk available, running without windows (%s)", exc)
            return False
        try:
            root = tk.Tk()
        except Exception as exc:  # pragma: no cover - depends on the machine
            LOGGER.warning("could not open a window (%s)", exc)
            return False

        self._tk = tk
        self._root = root
        root.title(TITLE)
        root.geometry("380x200+60+60")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.hide)
        root.configure(padx=16, pady=14)

        self._status_var = tk.StringVar(value=self._status_text())
        self._hint_var = tk.StringVar(value=self._hint_text())

        tk.Label(root, textvariable=self._status_var, font=("Helvetica", 15, "bold")).pack(anchor="w")
        tk.Label(root, textvariable=self._hint_var, justify="left", fg="#444").pack(anchor="w", pady=(6, 12))

        buttons = tk.Frame(root)
        buttons.pack(fill="x")
        tk.Button(buttons, text="Turn on / off", command=self.toggle_mode, width=14).pack(side="left")
        tk.Button(buttons, text="Settings", command=self.open_settings, width=10).pack(side="left", padx=6)
        tk.Button(buttons, text="Quit", command=self.quit, width=8).pack(side="right")

        self._build_hud()
        self.available = True
        root.after(50, self._drain)
        return True

    def run(self) -> None:
        if self._root is not None:
            self._root.mainloop()

    def after(self, milliseconds: int, callback) -> None:
        if self._root is not None:
            try:
                self._root.after(milliseconds, callback)
            except Exception:
                pass

    def stop(self) -> None:
        root = self._root
        self._root = None
        self.available = False
        if root is not None:
            try:
                root.after(0, root.destroy)
            except Exception:
                pass

    def hide(self) -> None:
        if self._root is not None:
            self._root.withdraw()

    def show(self) -> None:
        if self._root is not None:
            self._root.deiconify()
            self._root.lift()

    # -- called from other threads ----------------------------------------
    def set_active(self, active: bool) -> None:
        self._queue.put(("active", bool(active)))

    def open_settings(self) -> None:
        self._queue.put(("settings", None))

    def toggle_mode(self) -> None:
        self._queue.put(("toggle", None))

    def quit(self) -> None:
        if self.on_quit is not None:
            self.on_quit()
        else:
            self.stop()

    # -- internals ---------------------------------------------------------
    def _status_text(self) -> str:
        return "Cursor mode: ON" if self._active else "Cursor mode: off"

    def _hint_text(self) -> str:
        return "Toggle with %s\nQuit with %s" % (self.config.toggle_hotkey, self.config.quit_hotkey)

    def _build_hud(self) -> None:
        tk = self._tk
        hud = tk.Toplevel(self._root)
        hud.overrideredirect(True)
        try:
            hud.attributes("-topmost", True)
        except Exception:
            pass
        try:
            hud.attributes("-alpha", 0.88)
        except Exception:
            pass
        hud.configure(bg="#111111")
        frame = tk.Frame(hud, bg="#111111", padx=14, pady=8)
        frame.pack()
        self._hud_label = tk.Label(
            frame, text="Cursor mode ON", fg="#ffffff", bg="#111111", font=("Helvetica", 13, "bold")
        )
        self._hud_label.pack()
        tk.Label(frame, text=HINT, fg="#b9b9b9", bg="#111111", font=("Helvetica", 9)).pack()
        hud.update_idletasks()
        self._hud_size = (hud.winfo_reqwidth(), hud.winfo_reqheight())
        hud.withdraw()
        self._hud = hud

    def _drain(self) -> None:
        try:
            while True:
                kind, value = self._queue.get_nowait()
                if kind == "active":
                    self._apply_active(value)
                elif kind == "settings":
                    self._open_settings()
                elif kind == "toggle":
                    self.session.toggle()
        except queue.Empty:
            pass
        except Exception:  # pragma: no cover - window closing
            LOGGER.exception("window update failed")
        if self._root is not None:
            try:
                self._root.after(50, self._drain)
            except Exception:
                pass

    def _apply_active(self, active: bool) -> None:
        self._active = bool(active)
        if self._status_var is not None:
            self._status_var.set(self._status_text())
        if self._hud is None:
            return
        try:
            if active and self.config.show_hud:
                width, height = self._hud_size
                screen_w = self._hud.winfo_screenwidth()
                screen_h = self._hud.winfo_screenheight()
                x = max(0, (screen_w - width) // 2)
                y = max(0, screen_h - height - 80)
                self._hud.geometry("%dx%d+%d+%d" % (width, height, x, y))
                self._hud.deiconify()
                self._hud.attributes("-topmost", True)
            else:
                self._hud.withdraw()
        except Exception:  # pragma: no cover - window closing
            pass

    def _open_settings(self) -> None:
        if self._root is None:
            return
        if self._settings is not None:
            try:
                self._settings.lift()
                return
            except Exception:
                self._settings = None
        self._settings = SettingsWindow(self._root, self.config, self._save_settings)

    def _save_settings(self, config: Config, warnings) -> None:
        self.config = config
        try:
            save(config, self.path)
        except OSError as exc:
            warnings = list(warnings) + ["could not write the config file: %s" % (exc,)]
        if self.on_apply is not None:
            self.on_apply(config)
        if self._hint_var is not None:
            self._hint_var.set(self._hint_text())
        self._apply_active(self._active)
        if warnings:
            LOGGER.warning("settings saved with notes: %s", "; ".join(warnings))

    def settings_closed(self) -> None:
        self._settings = None


class SettingsWindow:
    """A small form over the config fields; Save validates and applies."""

    def __init__(self, master, config: Config, on_save):
        import tkinter as tk

        self._tk = tk
        self.config = config
        self.on_save = on_save
        self.window = tk.Toplevel(master)
        self.window.title("CursorisKey settings")
        self.window.geometry("+440+60")
        self.window.resizable(False, False)
        self.window.transient(master)
        self.vars = {}
        self.checks = {}

        body = tk.Frame(self.window, padx=16, pady=14)
        body.pack(fill="both", expand=True)
        row = 0
        for key, label in TEXT_FIELDS:
            value = getattr(config, key)
            if isinstance(value, tuple):
                value = ", ".join(value)
            tk.Label(body, text=label, anchor="w").grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar(value=str(value))
            tk.Entry(body, textvariable=var, width=34).grid(row=row, column=1, sticky="w", padx=(12, 0))
            self.vars[key] = var
            row += 1
        for key, label in NUMBER_FIELDS:
            tk.Label(body, text=label, anchor="w").grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar(value=str(getattr(config, key)))
            tk.Entry(body, textvariable=var, width=12).grid(row=row, column=1, sticky="w", padx=(12, 0))
            self.vars[key] = var
            row += 1
        for key, label in CHECK_FIELDS:
            var = tk.BooleanVar(value=bool(getattr(config, key)))
            tk.Checkbutton(body, text=label, variable=var, anchor="w").grid(
                row=row, column=0, columnspan=2, sticky="w", pady=2
            )
            self.checks[key] = var
            row += 1

        self.status = tk.StringVar(value="")
        tk.Label(body, textvariable=self.status, fg="#8a3b12", wraplength=380, justify="left").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(8, 0)
        )
        row += 1
        actions = tk.Frame(body)
        actions.grid(row=row, column=0, columnspan=2, sticky="e", pady=(10, 0))
        tk.Button(actions, text="Cancel", command=self.close, width=9).pack(side="right")
        tk.Button(actions, text="Save", command=self.save, width=9).pack(side="right", padx=6)
        self.window.protocol("WM_DELETE_WINDOW", self.close)

    def _collect(self) -> dict:
        data = {}
        for key, var in self.vars.items():
            text = var.get().strip()
            if key in ("left_click", "right_click"):
                data[key] = [part.strip() for part in text.split(",") if part.strip()]
            elif key in ("speed", "fine_speed", "fast_speed", "acceleration_delay", "acceleration_max_multiplier"):
                try:
                    data[key] = float(text)
                except ValueError:
                    data[key] = text  # let the config validator reject it
            elif key == "tick_hz":
                try:
                    data[key] = int(float(text))
                except ValueError:
                    data[key] = text
            else:
                data[key] = text
        for key, var in self.checks.items():
            data[key] = bool(var.get())
        return data

    def save(self) -> None:
        data = self._collect()
        config, warnings = Config.from_dict(data)
        if warnings:
            self.status.set("; ".join(warnings))
        else:
            self.status.set("")
        self.on_save(config, warnings)
        self.close()

    def close(self) -> None:
        try:
            self.window.destroy()
        except Exception:
            pass
        callback = getattr(self.on_save, "__self__", None)
        ui = callback if isinstance(callback, Ui) else None
        if ui is not None:
            ui.settings_closed()


def describe(config: Config) -> str:  # pragma: no cover - debugging helper
    return "toggle=%s speeds=%s/%s/%s" % (
        config.toggle_hotkey,
        config.speed,
        config.fine_speed,
        config.fast_speed,
    )


def click_keys(config: Config):
    return as_combo_list(config.left_click) + as_combo_list(config.right_click)
