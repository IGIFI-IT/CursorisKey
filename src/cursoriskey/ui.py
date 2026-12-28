"""The windows, following the project's Figma design.

Four screens, exactly as drawn: the main window (status pill, Start/Stop,
activation shortcut, cursor speed, the arrow key hint), Settings, Help and
About. There is no update system: the project owner asked for it to be taken
out, so the app never talks to GitHub Releases and Settings has no Updates
section.

Tk runs on the main thread, while the keyboard listener calls in from another
thread, so everything that crosses that boundary goes through a queue that Tk
drains on its own thread.
"""

from __future__ import annotations

import logging
import queue
import sys
from typing import Callable, Optional

from . import __version__
from .autostart import is_enabled as autostart_enabled, set_enabled as set_autostart
from .config import Config, config_path, save, speed_for_level
from .theme import ACCENT_ORDER, detect_dark, palette
from . import artwork, winstyle, winwindow


class _LazyWidgets:
    """Tk is imported only when a window is actually opened."""

    def __getattr__(self, name):
        from . import widgets

        return getattr(widgets, name)


widgets = _LazyWidgets()

LOGGER = logging.getLogger(__name__)

HINT_KEYS = ("←", "↑", "↓", "→")


class Ui:
    def __init__(
        self,
        config: Config,
        session,
        on_apply: Optional[Callable[[Config], None]] = None,
        on_quit: Optional[Callable[[], None]] = None,
        path=None,
        version: str = __version__,
        close_to_tray: bool = False,
    ):
        self.config = config
        # With a tray icon the window closes to the tray; without one, closing
        # the window has to stop the app, or it keeps running out of reach.
        self.close_to_tray = bool(close_to_tray)
        self.session = session
        self.on_apply = on_apply
        self.on_quit = on_quit
        self.path = path
        self.version = version
        self.available = False
        self._root = None
        self._queue: "queue.Queue" = queue.Queue()
        self._active = False
        self._settings = None
        self._help = None
        self._about = None
        self._capturing = False
        self._capture_mods = set()
        self._colours = palette(config.theme, config.accent, detect_dark())
        self._pill = None
        self._start_button = None
        self._stop_button = None
        self._shortcut_chip = None
        self._setting_speed = False
        self._indicator = None
        self._indicator_size = (240, 56)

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
        root.title("CursorisKey")
        icon = artwork.photo("icon-32.png", master=root)
        if icon is not None:
            try:
                root.iconphoto(True, icon)
            except Exception:
                pass
        try:
            root.overrideredirect(True)  # the design has its own header
        except Exception:
            pass
        # A borderless window is a tool window to Windows, which keeps it out
        # of the taskbar and Alt+Tab. Give it a normal taskbar entry.
        winstyle.apply_style(root, winwindow.with_appwindow)
        root.configure(bg=self._colours["window"])
        self._build_main(root)
        root.update_idletasks()
        # Every screen uses the same window, at the same size.
        width = 440
        height = 470
        x = max(0, (root.winfo_screenwidth() - width) // 2)
        y = max(0, (root.winfo_screenheight() - height) // 2 - 40)
        root.geometry("%dx%d+%d+%d" % (width, height, x, y))
        self._build_indicator(root)
        # Tk writes its own styles when it maps the window, so the taskbar
        # style has to be applied again once the window is really on screen.
        root.after(0, lambda: winstyle.apply_style(root, winwindow.with_appwindow))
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

    def show(self) -> None:
        """Bring the main window back and put it in front of everything else."""
        if self._root is None:
            return
        try:
            winstyle.apply_style(self._root, winwindow.with_appwindow)
        except Exception:
            pass
        try:
            self._root.deiconify()
            # lift() alone is not enough on Windows: the window can come back
            # behind the application the user is in, which reads as "nothing
            # happened". A short topmost pulse always raises it.
            self._root.attributes("-topmost", True)
            self._root.lift()
            self._root.focus_force()
            self._root.after(250, lambda: self._drop_topmost())
        except Exception:  # pragma: no cover - window closing
            pass

    def _drop_topmost(self) -> None:
        if self._root is None:
            return
        try:
            self._root.attributes("-topmost", False)
        except Exception:  # pragma: no cover - window closing
            pass

    def hide(self) -> None:
        if self._root is not None:
            self._root.withdraw()

    def quit(self) -> None:
        if self.on_quit is not None:
            self.on_quit()
        else:
            self.stop()

    # -- called from other threads ----------------------------------------
    def set_active(self, active: bool) -> None:
        self._queue.put(("active", bool(active)))

    def open_settings(self) -> None:
        self._queue.put(("settings", None))

    def toggle_mode(self) -> None:
        self._queue.put(("toggle", None))

    # -- the main window ---------------------------------------------------
    def close_window(self) -> None:
        """The window's X button: to the tray when there is one, else quit."""
        if self.close_to_tray:
            self.hide()
        else:
            self.quit()

    def minimise(self) -> None:
        """The window's minimise button."""
        if self.close_to_tray:
            self.hide()
        elif self._root is not None:
            try:
                self._root.iconify()
            except Exception:
                self.hide()

    def _speed_changed(self, level: int) -> None:
        """The speed slider on the main window changes the live speed at once.

        It has to reach the config too: Settings is built from the config, so
        without this a later Save would write the old speed back over the one
        the user just dragged.
        """
        if self._setting_speed:
            return
        self.config, _ = Config.from_dict(
            {**self.config.to_dict(), "speed_level": int(level)}, platform=sys.platform
        )
        if self.on_apply is not None:
            self.on_apply(self.config)

    def _retheme(self) -> None:
        """Redraw the open windows with the theme and accent now in the config."""
        if self._root is None:
            return
        self._colours = palette(self.config.theme, self.config.accent, detect_dark())
        for dialog in (self._help, self._about):
            if dialog is not None:
                try:
                    dialog.close()
                except Exception:
                    pass
        self._help = None
        self._about = None
        for child in list(self._root.winfo_children()):
            try:
                child.destroy()
            except Exception:
                pass
        try:
            self._root.configure(bg=self._colours["window"])
        except Exception:
            pass
        self._build_main(self._root)
        self._build_indicator(self._root)
        self._apply_state(self._active)

    def _build_main(self, root) -> None:
        tk = self._tk
        colours = self._colours
        frame = tk.Frame(root, bg=colours["window"], padx=0, pady=0)
        frame.pack(fill="both", expand=True)
        frame.configure(highlightthickness=1, highlightbackground=colours["border"])

        widgets.Header(frame, root, colours, "CursorisKey",
                       on_close=self.close_window, on_minimise=self.minimise).pack(fill="x")

        body = tk.Frame(frame, bg=colours["window"], padx=16, pady=14)
        body.pack(fill="both", expand=True)

        card = tk.Frame(body, bg=colours["card"], padx=14, pady=12,
                        highlightthickness=1, highlightbackground=colours["border"])
        card.pack(fill="x")
        top = tk.Frame(card, bg=colours["card"])
        top.pack(fill="x")
        tk.Label(top, text="Cursor control", bg=colours["card"], fg=colours["text"],
                 font=("Helvetica", 11, "bold")).pack(side="left")
        self._pill = widgets.Pill(top, colours)
        self._pill.pack(side="right")

        buttons = tk.Frame(card, bg=colours["card"])
        buttons.pack(fill="x", pady=(10, 0))
        self._start_button = widgets.FlatButton(buttons, colours, "▶  Start", self._start, primary=True)
        self._start_button.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self._stop_button = widgets.FlatButton(buttons, colours, "■  Stop", self._stop)
        self._stop_button.pack(side="left", fill="x", expand=True, padx=(6, 0))

        shortcut = tk.Frame(body, bg=colours["window"])
        shortcut.pack(fill="x", pady=(14, 0))
        tk.Label(shortcut, text="Activation shortcut", bg=colours["window"], fg=colours["text"],
                 font=("Helvetica", 10)).pack(side="left")
        widgets.FlatButton(shortcut, colours, "Change", self._capture_shortcut, width=7).pack(side="right")
        self._shortcut_chip = widgets.Chip(shortcut, colours, _pretty_combo(self.config.toggle_hotkey), width=8)
        self._shortcut_chip.pack(side="right", padx=(0, 8))

        speed = tk.Frame(body, bg=colours["window"])
        speed.pack(fill="x", pady=(12, 0))
        tk.Label(speed, text="Cursor speed", bg=colours["window"], fg=colours["text"],
                 font=("Helvetica", 10)).pack(side="left")
        self._speed = widgets.Slider(speed, colours, self.config.speed_level, command=self._speed_changed)
        self._speed.pack(side="right", fill="x", expand=True, padx=(12, 0))

        hint = tk.Frame(body, bg=colours["window"])
        hint.pack(fill="x", pady=(12, 0))
        tk.Label(hint, text="Move with the arrow keys", bg=colours["window"], fg=colours["muted"],
                 font=("Helvetica", 9)).pack(side="left")
        for arrow in reversed(HINT_KEYS):
            widgets.Chip(hint, colours, arrow, width=2).pack(side="right", padx=2)

        footer = tk.Frame(frame, bg=colours["header"], padx=16, pady=10)
        footer.pack(fill="x", side="bottom")
        widgets.FlatButton(footer, colours, "?  Help", self._open_help).pack(side="right", padx=(8, 0))
        widgets.FlatButton(footer, colours, "⚙  Settings", self._open_settings).pack(side="right")

        self._apply_state(False)

    def _build_indicator(self, root) -> None:
        """A small always-on-top strip, shown while the mode is on.

        The design has no indicator; this is the switch from version 0.1 that
        says the mode is on when the main window is out of sight. It can be
        turned off with "show_hud": false.
        """
        tk = self._tk
        colours = self._colours
        window = tk.Toplevel(root)
        try:
            window.overrideredirect(True)
            window.attributes("-topmost", True)
            window.attributes("-alpha", 0.9)
            # Never let the indicator take the keyboard: if it does, typing
            # goes to the indicator and the keyboard looks dead.
            winstyle.apply_style(window, winwindow.with_noactivate)
        except Exception:
            pass
        window.configure(bg=colours["pill_on_bg"])
        label = tk.Label(window, text="●  Cursor mode on", bg=colours["pill_on_bg"],
                         fg=colours["pill_on_fg"], font=("Helvetica", 11, "bold"), padx=16, pady=10)
        label.pack()
        window.update_idletasks()
        self._indicator_size = (window.winfo_reqwidth(), window.winfo_reqheight())
        window.withdraw()
        self._indicator = window

    def _show_indicator(self, active: bool) -> None:
        window = self._indicator
        if window is None:
            return
        try:
            if active and self.config.show_hud:
                width, height = self._indicator_size
                x = max(0, (window.winfo_screenwidth() - width) // 2)
                y = max(0, window.winfo_screenheight() - height - 80)
                window.geometry("%dx%d+%d+%d" % (width, height, x, y))
                window.deiconify()
                window.attributes("-topmost", True)
            else:
                window.withdraw()
        except Exception:  # pragma: no cover - window closing
            pass

    def _start(self) -> None:
        self.session.set_active(True)

    def _stop(self) -> None:
        self.session.set_active(False)

    def _capture_shortcut(self) -> None:
        if self._root is None:
            return
        self._capturing = True
        self._capture_mods = set()
        self._shortcut_chip.configure(text="Press a key…")
        self._root.bind("<KeyPress>", self._captured_key)
        self._root.bind("<KeyRelease>", self._captured_release)

    def _stop_capture(self) -> None:
        self._capturing = False
        self._capture_mods = set()
        if self._root is not None:
            for sequence in ("<KeyPress>", "<KeyRelease>"):
                try:
                    self._root.unbind(sequence)
                except Exception:
                    pass

    def _captured_release(self, event) -> None:
        from .keys import normalize

        if not self._capturing:
            return
        self._capture_mods.discard(normalize(getattr(event, "keysym", "") or ""))

    def _captured_key(self, event) -> None:
        """Take the shortcut the user presses, including modifiers.

        Up to three parts are allowed (Ctrl+F+Space); a modifier on its own
        keeps waiting for the key that goes with it, and a combination that
        cannot work says why instead of silently doing nothing.
        """
        from .keys import MODIFIER_ALIASES, combo_problem, compose_combo, normalize

        if not self._capturing:
            return
        name = normalize(getattr(event, "keysym", "") or "")
        if not name:
            return
        if name in MODIFIER_ALIASES.values():
            self._capture_mods.add(name)
            self._shortcut_chip.configure(text=_pretty_combo(compose_combo(self._capture_mods, "…")))
            return
        if name == "esc" and not self._capture_mods:
            self._stop_capture()
            self._shortcut_chip.configure(text=_pretty_combo(self.config.toggle_hotkey))
            return
        try:
            combo = compose_combo(self._capture_mods, name)
        except ValueError as exc:
            self._shortcut_chip.configure(text=str(exc))
            return
        problem = combo_problem(combo, reserved=[self.config.quit_hotkey])
        if problem:
            self._shortcut_chip.configure(text=problem)
            self._capture_mods = set()
            return
        self._stop_capture()
        self._shortcut_chip.configure(text=_pretty_combo(combo))
        self.config, _ = Config.from_dict(
            {**self.config.to_dict(), "toggle_hotkey": combo}, platform=sys.platform
        )
        self._save(self.config, [])

    def _clear_view(self) -> None:
        """Empty the app window before the next screen is drawn in it."""
        if self._root is None:
            return
        for child in list(self._root.winfo_children()):
            if child is self._indicator:
                continue  # the on-screen indicator lives outside the screens
            try:
                child.destroy()
            except Exception:
                pass
        self._settings = None
        self._help = None
        self._about = None

    def _show_main(self) -> None:
        """Draw the main screen in the app window."""
        if self._root is None:
            return
        self._clear_view()
        self._build_main(self._root)
        self._apply_state(self._active)

    def _open_settings(self) -> None:
        if self._root is None:
            return
        self._clear_view()
        self._settings = SettingsWindow(self._root, self.config, self._save, self._colours,
                                       self.version, host=self._root, on_back=self._show_main)

    def _close_settings(self) -> None:
        if self._settings is not None:
            try:
                self._settings.window.destroy()
            except Exception:
                pass
        self._settings = None
        self._show_main()

    def _open_help(self) -> None:
        if self._root is None:
            return
        self._clear_view()
        self._help = HelpWindow(self._root, self.config, self._colours, self._open_about,
                                host=self._root, on_back=self._show_main)

    def _open_about(self) -> None:
        if self._root is None:
            return
        self._clear_view()
        self._about = AboutWindow(self._root, self._colours, self.version,
                                  host=self._root, on_back=self._open_help)

    def _save(self, config: Config, warnings) -> None:
        self.config = config
        notes = list(warnings or [])
        try:
            save(config, self.path or config_path())
        except OSError as exc:
            notes.append("could not write the config file: %s" % (exc,))
        ok, message = set_autostart(bool(config.launch_at_login))
        if not ok:
            notes.append("start at sign-in: %s" % message)
        theme_changed = (self._colours != palette(config.theme, config.accent, detect_dark()))
        self._shortcut_chip.configure(text=_pretty_combo(config.toggle_hotkey))
        self._setting_speed = True
        try:
            self._speed.set(config.speed_level)
        finally:
            self._setting_speed = False
        if theme_changed:
            self._retheme()
        if self.on_apply is not None:
            self.on_apply(config)
        if notes:
            LOGGER.warning("settings saved with notes: %s", "; ".join(notes))

    # -- queue from other threads -----------------------------------------
    def _drain(self) -> None:
        try:
            while True:
                kind, value = self._queue.get_nowait()
                if kind == "active":
                    self._apply_state(bool(value))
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

    def _apply_state(self, active: bool) -> None:
        self._active = bool(active)
        if self._pill is not None:
            self._pill.set(self._active)
        if self._start_button is not None:
            self._start_button.configure(state="disabled" if self._active else "normal")
        if self._stop_button is not None:
            self._stop_button.configure(state="normal" if self._active else "disabled")
        self._show_indicator(self._active)


class _Window:
    """One screen of the app: header, body and footer.

    The same code draws a screen inside the app window (``host`` given) or in
    its own dialog (``host`` None). The app uses the in-window form, so every
    screen is the same size and switching screens never opens a second window
    that can end up behind the first one.
    """

    def __init__(self, master, colours, title: str, width: int, height: int, on_close,
                 host=None, on_back=None):
        import tkinter as tk

        self._tk = tk
        self.colours = colours
        self._close = on_close
        self._on_back = on_back
        self.is_view = host is not None
        if self.is_view:
            self.window = tk.Frame(host, bg=colours["window"])
            self.window.pack(fill="both", expand=True)
        else:
            self.window = tk.Toplevel(master)
            self.window.title(title)
            self.window.configure(bg=colours["window"])
            self.window.resizable(False, False)
            try:
                self.window.overrideredirect(True)
            except Exception:
                pass
            try:
                screen_w = self.window.winfo_screenwidth()
                screen_h = self.window.winfo_screenheight()
            except Exception:
                screen_w, screen_h = 1280, 800
            self.window.geometry(
                "%dx%d+%d+%d" % (width, height, max(0, (screen_w - width) // 2),
                                 max(0, (screen_h - height) // 2))
            )
            self.window.transient(master)
            self.window.protocol("WM_DELETE_WINDOW", on_close)

        outer = tk.Frame(self.window, bg=colours["window"], highlightthickness=1,
                         highlightbackground=colours["border"])
        outer.pack(fill="both", expand=True)
        header = tk.Frame(outer, bg=colours["header"])
        header.pack(fill="x")
        tk.Label(header, text=title, bg=colours["header"], fg=colours["text"],
                 font=("Helvetica", 10, "bold")).pack(side="left", padx=14, pady=9)
        tk.Button(header, text="✕", command=on_close, bd=0, relief="flat", bg=colours["header"],
                  fg=colours["muted"], activebackground=colours["header"], font=("Helvetica", 11),
                  cursor="hand2", padx=10).pack(side="right")
        self.body = tk.Frame(outer, bg=colours["card"], padx=16, pady=14)
        self.body.pack(fill="both", expand=True)
        self.footer = tk.Frame(outer, bg=colours["header"], padx=14, pady=10)
        self.footer.pack(fill="x", side="bottom")
        self._drag = (0, 0)
        header.bind("<ButtonPress-1>", self._start_drag)
        header.bind("<B1-Motion>", self._drag_to)

    def _start_drag(self, event):
        self._drag = (event.x_root - self.window.winfo_x(), event.y_root - self.window.winfo_y())

    def _drag_to(self, event):
        self.window.geometry("+%d+%d" % (event.x_root - self._drag[0], event.y_root - self._drag[1]))

    def back(self) -> None:
        """Leave this screen and let the app show the one behind it."""
        try:
            if self.is_view:
                self.window.destroy()
            else:
                self.window.destroy()
        except Exception:
            pass
        if self._on_back is not None:
            self._on_back()


class SettingsWindow(_Window):
    def __init__(self, master, config: Config, on_save, colours, version: str, host=None, on_back=None):
        super().__init__(master, colours, "Settings", 440, 470, self.close, host=host, on_back=on_back)
        tk = self._tk
        body = self.body
        self.config = config
        self.on_save = on_save
        self.version = version
        self._new_shortcut = None

        body.columnconfigure(1, weight=1)
        row = 0

        def section(text: str) -> None:
            nonlocal row
            tk.Label(body, text=text, bg=colours["card"], fg=colours["muted"],
                     font=("Helvetica", 9)).grid(row=row, column=0, columnspan=2, sticky="w",
                                                 pady=(12 if row else 2, 4))
            row += 1

        def label(text: str) -> None:
            nonlocal row
            tk.Label(body, text=text, bg=colours["card"], fg=colours["text"],
                     font=("Helvetica", 10)).grid(row=row, column=0, sticky="w", pady=4)

        def right(widget) -> None:
            nonlocal row
            widget.grid(row=row, column=1, sticky="e", pady=4)
            row += 1

        section("Cursor control")
        label("Activation shortcut")
        line = tk.Frame(body, bg=colours["card"])
        self._chip = widgets.Chip(line, colours, _pretty_combo(config.toggle_hotkey), width=8)
        self._chip.pack(side="left")
        widgets.FlatButton(line, colours, "Change", self._capture, width=7).pack(side="left", padx=(8, 0))
        right(line)

        label("Cursor speed")
        self._slider = widgets.Slider(body, colours, config.speed_level)
        right(self._slider)

        section("Startup")
        label("Launch at sign-in")
        self._autostart = widgets.Toggle(body, colours, autostart_enabled())
        right(self._autostart)

        label("Start minimized")
        self._minimized = widgets.Toggle(body, colours, config.start_minimized)
        right(self._minimized)

        section("Appearance")
        label("Theme")
        self._theme = widgets.Segmented(body, colours, ("light", "dark", "system"), config.theme)
        right(self._theme)

        label("Accent color")
        self._accent = widgets.Swatches(body, colours, config.accent, ACCENT_ORDER)
        right(self._accent)

        widgets.FlatButton(self.footer, colours, "Save", self.save, primary=True).pack(side="right")
        widgets.FlatButton(self.footer, colours, "Cancel", self.close).pack(side="right", padx=(0, 8))

    def _capture(self) -> None:
        self._chip.configure(text="Press a key...")
        self.window.bind("<Key>", self._captured)

    def _captured(self, event) -> None:
        from .keys import normalize

        name = normalize(getattr(event, "keysym", "") or "")
        if not name:
            return
        self.window.unbind("<Key>")
        self._chip.configure(text=_pretty_combo(name))
        self._new_shortcut = name

    def save(self) -> None:
        data = self.config.to_dict()
        data.update(
            {
                "speed_level": self._slider.get(),
                "theme": self._theme.value,
                "accent": self._accent.value,
                "launch_at_login": self._autostart.value,
                "start_minimized": self._minimized.value,
            }
        )
        if self._new_shortcut:
            data["toggle_hotkey"] = self._new_shortcut
        config, warnings = Config.from_dict(data, platform=sys.platform)
        self.on_save(config, warnings)
        self.close()

    def close(self) -> None:
        parent = getattr(self.on_save, "__self__", None)
        if isinstance(parent, Ui):
            parent._settings = None
        self.back()


def help_entries(shortcut: str) -> tuple:
    """The Help window's questions and answers, for the shortcut in use."""
    return (
        (
            "How do I start or stop cursor control?",
            "Click Start or press %s, then use the arrow keys to move the pointer. "
            "Click Stop or press %s again." % (shortcut, shortcut),
        ),
        (
            "How do I change the shortcut?",
            "Click Change next to Activation shortcut and press the new key combination.",
        ),
        (
            "How do I adjust cursor speed?",
            "Drag the Cursor speed slider left to slow down or right to speed up.",
        ),
        (
            "The keyboard seems to stop working.",
            "Press Ctrl+Alt+Q to quit at any time: it is read even when another "
            "window has the keyboard. Then start the app again and leave cursor "
            "control off until you need it.",
        ),
    )


class HelpWindow(_Window):
    def __init__(self, master, config: Config, colours, on_about, host=None, on_back=None):
        super().__init__(master, colours, "Help", 440, 400, self.close, host=host, on_back=on_back)
        tk = self._tk
        body = self.body
        entries = help_entries(_pretty_combo(config.toggle_hotkey))
        for index, (question, answer) in enumerate(entries):
            tk.Label(body, text=question, bg=colours["card"], fg=colours["text"],
                     font=("Helvetica", 10, "bold"), wraplength=390, justify="left").pack(anchor="w", pady=(0 if index == 0 else 10, 2))
            tk.Label(body, text=answer, bg=colours["card"], fg=colours["muted"],
                     font=("Helvetica", 9), wraplength=390, justify="left").pack(anchor="w")

        link = tk.Label(self.footer, text="About CursorisKey", bg=colours["header"], fg=colours["accent"],
                        font=("Helvetica", 9), cursor="hand2")
        link.pack(side="left")
        link.bind("<Button-1>", lambda _event: on_about())
        widgets.FlatButton(self.footer, colours, "Close", self.close).pack(side="right")

    def close(self) -> None:
        self.back()


def about_rows(version: str) -> tuple:
    """The About window's lines.

    The creator's name and the two dates are not confirmed, so they stay as the
    design's placeholders. Inventing them would be worse than leaving them
    blank, and the project owner asked for placeholders.
    """
    return (
        ("Created by", "[creator name(s)]"),
        ("Company", "IGIFI IT"),
        ("Current version", version),
        ("Created", "[date]"),
        ("Last updated", "[date]"),
        ("GitHub project link", "https://github.com/IGIFI-IT/CursorisKey"),
    )


class AboutWindow(_Window):
    def __init__(self, master, colours, version: str, host=None, on_back=None):
        super().__init__(master, colours, "About CursorisKey", 420, 340, self.close,
                         host=host, on_back=on_back)
        tk = self._tk
        body = self.body
        mark = artwork.photo("icon-64.png", master=body)
        if mark is not None:
            tk.Label(body, image=mark, bg=colours["card"], bd=0).pack(anchor="w", pady=(0, 8))
        tk.Label(body, text="CursorisKey", bg=colours["card"], fg=colours["text"],
                 font=("Helvetica", 18, "bold")).pack(anchor="w", pady=(0, 10))
        rows = about_rows(version)
        for label, value in rows:
            line = tk.Frame(body, bg=colours["card"])
            line.pack(fill="x", pady=3)
            tk.Label(line, text=label, bg=colours["card"], fg=colours["muted"], width=18,
                     anchor="w", font=("Helvetica", 9)).pack(side="left")
            colour = colours["accent"] if value.startswith("http") else colours["text"]
            tk.Label(line, text=value, bg=colours["card"], fg=colour, anchor="w",
                     font=("Helvetica", 9)).pack(side="left")
        widgets.FlatButton(self.footer, colours, "Close", self.close).pack(side="right")

    def close(self) -> None:
        self.back()


def _pretty_combo(combo: str) -> str:
    """Show "f8" as "F8" and "ctrl+alt+space" as "Ctrl+Alt+Space"."""
    parts = []
    for piece in str(combo).replace(" ", "").split("+"):
        name = piece.strip("<>")
        if not name:
            continue
        if len(name) == 1:
            parts.append(name.upper())
        elif name.lower() in ("ctrl", "alt", "shift", "cmd"):
            parts.append({"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "cmd": "Cmd"}[name.lower()])
        else:
            parts.append(name.capitalize())
    return "+".join(parts) or "—"


def speed_for(level: int) -> float:
    return speed_for_level(level)
