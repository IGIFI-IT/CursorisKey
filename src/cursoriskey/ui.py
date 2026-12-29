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
        width = 418
        height = 442
        x = max(0, (root.winfo_screenwidth() - width) // 2)
        y = max(0, (root.winfo_screenheight() - height) // 2 - 40)
        root.geometry("%dx%d+%d+%d" % (width, height, x, y))
        self._build_indicator(root)
        # Tk writes its own styles when it maps the window, and again when the
        # window is resized or shown from the tray, so the taskbar style is
        # applied on every map and for the first few seconds. A single pass at
        # start-up sometimes lost the race with Tk on Windows.
        self._apply_taskbar_style(root)
        for delay in (0, 300, 1200, 2500, 4000):
            root.after(delay, lambda: self._apply_taskbar_style(root))
        try:
            root.bind("<Map>", lambda _event: self._apply_taskbar_style(root))
        except Exception:
            pass
        self.available = True
        root.after(50, self._drain)
        return True

    def _apply_taskbar_style(self, root=None) -> None:
        """Give the borderless window a normal taskbar entry, again if needed."""
        root = root if root is not None else self._root
        if root is None:
            return
        try:
            winstyle.apply_style(root, winwindow.with_appwindow)
        except Exception:
            LOGGER.debug("could not set the taskbar style", exc_info=True)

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
        if getattr(self, "_speed_value", None) is not None:
            self._speed_value.set(level)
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
        for dialog in (self._help, self._about):
            if dialog is not None:
                try:
                    dialog.close()
                except Exception:
                    pass
        self._help = None
        self._about = None
        draft = self._settings.draft() if self._settings is not None else None
        was_settings = self._settings is not None
        self._colours = palette(self.config.theme, self.config.accent, detect_dark())
        if was_settings:
            self._rebuild_settings(self.config, draft)
            return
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
        self._resize_root(442)

    def _resize_root(self, height: int) -> None:
        """Keep the one window at its width and centre, but as tall as the screen needs."""
        if self._root is None:
            return
        try:
            x = self._root.winfo_x()
            y = self._root.winfo_y()
            self._root.geometry("418x%d+%d+%d" % (int(height), x, y))
        except Exception:
            pass
        # Resizing makes Tk write the window styles again, which drops the
        # taskbar entry, so put it back straight away.
        self._apply_taskbar_style()

    def _fit_view(self, view=None) -> None:
        """Grow the window to the height the open screen really needs.

        Settings holds three sections and the theme row, and Help holds five
        answers; Windows draws wider and taller text than X11 does, so at the
        main window's 442 pixels the last row was cut off by the footer.
        """
        view = view if view is not None else self._settings
        if self._root is None or view is None:
            return
        try:
            self._root.update_idletasks()
            needed = view.window.winfo_reqheight()
        except Exception:
            return
        self._resize_root(max(442, min(int(needed), 900)))

    def _rebuild_settings(self, config: Config, draft=None) -> None:
        """Draw the Settings screen again, with the colours now in use."""
        if self._root is None:
            return
        if self._settings is not None:
            try:
                self._settings.window.destroy()
            except Exception:
                pass
            self._settings = None
        for child in list(self._root.winfo_children()):
            try:
                child.destroy()
            except Exception:
                pass
        try:
            self._root.configure(bg=self._colours["window"])
        except Exception:
            pass
        self._settings = SettingsWindow(
            self._root, config, self._save, self._colours, self.version,
            host=self._root, on_back=self._show_main, draft=draft,
            on_preview=self._preview_theme,
        )
        self._build_indicator(self._root)
        self._apply_state(self._active)
        self._fit_view()

    def _preview_theme(self, theme: str, accent: str) -> None:
        """Show the picked theme and colour at once, without saving them yet."""
        if (theme, accent) == (self.config.theme, self.config.accent):
            return
        draft = self._settings.draft() if self._settings is not None else None
        if draft is not None:
            draft.update({"theme": theme, "accent": accent})
        self._colours = palette(theme, accent, detect_dark())
        preview, _ = Config.from_dict(
            {**self.config.to_dict(), "theme": theme, "accent": accent}, platform=sys.platform
        )
        self._rebuild_settings(preview, draft)

    def _build_main(self, root) -> None:
        """The main screen, laid out like the approved design."""
        tk = self._tk
        colours = self._colours
        frame = tk.Frame(root, bg=colours["window"])
        frame.pack(fill="both", expand=True)
        frame.configure(highlightthickness=1, highlightbackground=colours["border"])

        widgets.Header(frame, root, colours, "CursorisKey",
                       on_close=self.close_window, on_minimise=self.minimise).pack(fill="x")

        body = tk.Frame(frame, bg=colours["window"], padx=18, pady=14)
        body.pack(fill="both", expand=True)

        # The tinted card. A canvas draws it rounded; the controls sit on a
        # frame inside, inset far enough that its square corners stay hidden.
        card = tk.Canvas(body, height=102, bg=colours["window"], highlightthickness=0, bd=0)
        card.pack(fill="x")
        inner = tk.Frame(card, bg=colours["card_tint"])
        inner_id = card.create_window(14, 10, window=inner, anchor="nw")

        def draw_card(_event=None):
            width = max(1, card.winfo_width())
            height = max(1, card.winfo_height())
            card.delete("card")
            widgets.rounded_rect(card, 0, 0, width - 1, height - 1, 10,
                                 fill=colours["card_tint"], outline=colours["card_tint"],
                                 tags="card")
            card.tag_lower("card")
            card.coords(inner_id, 14, 10)
            card.itemconfigure(inner_id, width=width - 28)
            # The Start button takes the room the design gives it; Stop keeps
            # its own width, like the reference.
            self._start_button.configure(width=max(150, width - 28 - 12 - 99))
            self._start_button._draw()

        card.bind("<Configure>", draw_card)

        top = tk.Frame(inner, bg=colours["card_tint"])
        top.pack(fill="x")
        tk.Label(top, text="Cursor control", bg=colours["card_tint"], fg=colours["text"],
                 font=widgets.font(13, "bold")).pack(side="left")
        self._pill = widgets.Pill(top, colours, bg=colours["card_tint"])
        self._pill.pack(side="right")

        buttons = tk.Frame(inner, bg=colours["card_tint"])
        buttons.pack(fill="x", pady=(10, 0))
        self._start_button = widgets.Button(buttons, colours, "Start", self._start, primary=True,
                                            glyph="▶", height=44, font_size=13, min_width=150,
                                            bg=colours["card_tint"])
        self._start_button.pack(side="left", fill="x", expand=True, padx=(0, 12))
        self._stop_button = widgets.Button(buttons, colours, "Stop", self._stop, glyph="■",
                                           height=44, font_size=13, min_width=99,
                                           bg=colours["card_tint"])
        self._stop_button.pack(side="left")

        shortcut = tk.Frame(body, bg=colours["window"])
        shortcut.pack(fill="x", pady=(16, 0))
        tk.Label(shortcut, text="Activation shortcut", bg=colours["window"], fg=colours["text"],
                 font=widgets.font(12)).pack(side="left")
        widgets.Button(shortcut, colours, "Change", self._capture_shortcut, height=28,
                       font_size=11, bg=colours["window"]).pack(side="right")
        self._shortcut_chip = widgets.Chip(shortcut, colours,
                                           _pretty_combo(self.config.toggle_hotkey),
                                           height=28, bg=colours["window"])
        self._shortcut_chip.pack(side="right", padx=(0, 8))

        widgets.Divider(body, colours, bg=colours["window"]).pack(fill="x", pady=(14, 0))

        speed = tk.Frame(body, bg=colours["window"])
        speed.pack(fill="x", pady=(14, 0))
        tk.Label(speed, text="Cursor speed", bg=colours["window"], fg=colours["text"],
                 font=widgets.font(12)).pack(side="left", padx=(0, 14))
        self._speed_value = widgets.ValueLabel(speed, colours, self.config.speed_level,
                                               bg=colours["window"])
        self._speed_value.pack(side="right")
        self._speed = widgets.Slider(speed, colours, self.config.speed_level,
                                     command=self._speed_changed, bg=colours["window"])
        self._speed.pack(side="left", fill="x", expand=True)

        spacer = tk.Frame(body, bg=colours["window"])
        spacer.pack(fill="both", expand=True)

        hint = tk.Canvas(body, height=38, bg=colours["window"], highlightthickness=0, bd=0)
        hint.pack(fill="x")
        hint_inner = tk.Frame(hint, bg=colours["row_tint"])
        hint_id = hint.create_window(14, 6, window=hint_inner, anchor="nw")
        tk.Label(hint_inner, text="Move with the arrow keys", bg=colours["row_tint"],
                 fg=colours["muted"], font=widgets.font(11)).pack(side="left", pady=1)
        for arrow in reversed(HINT_KEYS):
            widgets.ArrowButton(hint_inner, colours, arrow, lambda: None,
                                bg=colours["row_tint"]).pack(side="right", padx=(6, 0))

        def draw_hint(_event=None):
            width = max(1, hint.winfo_width())
            hint.delete("hint")
            widgets.rounded_rect(hint, 0, 0, width - 1, 37, 8, fill=colours["row_tint"],
                                 outline=colours["row_tint"], tags="hint")
            hint.tag_lower("hint")
            hint.coords(hint_id, 14, 6)
            hint.itemconfigure(hint_id, width=width - 28)

        hint.bind("<Configure>", draw_hint)

        footer = tk.Frame(frame, bg=colours["window"])
        footer.pack(fill="x", side="bottom")
        widgets.Divider(footer, colours, bg=colours["window"]).pack(fill="x")
        footer_row = tk.Frame(footer, bg=colours["window"], padx=18, pady=10)
        footer_row.pack(fill="x")
        widgets.Link(footer_row, colours, "About CursorisKey", self._open_about,
                     bg=colours["window"]).pack(side="left")
        widgets.Button(footer_row, colours, "Help", self._open_help, glyph="?", height=30,
                       font_size=11, bg=colours["window"]).pack(side="right")
        widgets.Button(footer_row, colours, "Settings", self._open_settings, glyph="⚙", height=30,
                       font_size=11, bg=colours["window"]).pack(side="right", padx=(0, 8))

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
        self._shortcut_chip.set_text("Press a key…")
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
            self._shortcut_chip.set_text(_pretty_combo(compose_combo(self._capture_mods, "…")))
            return
        if name == "esc" and not self._capture_mods:
            self._stop_capture()
            self._shortcut_chip.set_text(_pretty_combo(self.config.toggle_hotkey))
            return
        try:
            combo = compose_combo(self._capture_mods, name)
        except ValueError as exc:
            self._shortcut_chip.set_text(str(exc))
            return
        problem = combo_problem(combo, reserved=[self.config.quit_hotkey])
        if problem:
            self._shortcut_chip.set_text(problem)
            self._capture_mods = set()
            return
        self._stop_capture()
        self._shortcut_chip.set_text(_pretty_combo(combo))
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
        self._resize_root(442)

    def _open_settings(self) -> None:
        if self._root is None:
            return
        self._clear_view()
        self._settings = SettingsWindow(self._root, self.config, self._save, self._colours,
                                       self.version, host=self._root, on_back=self._show_main,
                                       on_preview=self._preview_theme)
        self._fit_view()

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
        self._fit_view(self._help)

    def _open_about(self) -> None:
        if self._root is None:
            return
        self._clear_view()
        self._about = AboutWindow(self._root, self._colours, self.version,
                                  host=self._root, on_back=self._open_help)
        self._fit_view(self._about)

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
        self._shortcut_chip.set_text(_pretty_combo(config.toggle_hotkey))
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
            self._start_button.set_enabled(not self._active)
        if self._stop_button is not None:
            self._stop_button.set_enabled(self._active)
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
        header = tk.Frame(outer, bg=colours["header"], height=44)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text=title, bg=colours["header"], fg=colours["text"],
                 font=widgets.font(12, "bold")).pack(side="left", padx=(18, 0))
        close = tk.Label(header, text="✕", bg=colours["header"], fg=colours["muted"],
                         font=widgets.font(11), cursor="hand2", padx=10)
        close.pack(side="right", padx=(0, 8))
        close.bind("<Button-1>", lambda _event: on_close())
        footer = tk.Frame(outer, bg=colours["card"])
        footer.pack(fill="x", side="bottom")
        widgets.Divider(footer, colours, bg=colours["card"]).pack(fill="x")
        self.footer = tk.Frame(footer, bg=colours["card"], padx=18, pady=12)
        self.footer.pack(fill="x")
        self.body = tk.Frame(outer, bg=colours["card"], padx=18, pady=8)
        self.body.pack(fill="both", expand=True)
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
    def __init__(self, master, config: Config, on_save, colours, version: str, host=None,
                 on_back=None, draft=None, on_preview=None):
        super().__init__(master, colours, "Settings", 418, 442, self.close, host=host, on_back=on_back)
        tk = self._tk
        body = self.body
        self.config = config
        self.on_save = on_save
        self.version = version
        self._new_shortcut = None
        self._on_preview = on_preview

        def section(text: str, first: bool = False) -> None:
            widgets.Section(body, colours, text).pack(fill="x", pady=(0 if first else 6, 2))

        def row(text: str, top: int = 3):
            line = tk.Frame(body, bg=colours["card"])
            line.pack(fill="x", pady=(top, 0))
            tk.Label(line, text=text, bg=colours["card"], fg=colours["text"],
                     font=widgets.font(12)).pack(side="left")
            return line

        section("Cursor control", first=True)

        shortcut = row("Activation shortcut", top=0)
        widgets.Button(shortcut, colours, "Change", self._capture, height=28, font_size=11).pack(side="right")
        self._chip = widgets.Chip(shortcut, colours, _pretty_combo(config.toggle_hotkey), height=28)
        self._chip.pack(side="right", padx=(0, 8))

        speed = row("Cursor speed")
        self._speed_value = widgets.ValueLabel(speed, colours, config.speed_level)
        self._speed_value.pack(side="right")
        self._slider = widgets.Slider(speed, colours, config.speed_level,
                                      command=self._speed_value.set)
        self._slider.pack(side="left", fill="x", expand=True, padx=(0, 12))

        widgets.Divider(body, colours).pack(fill="x", pady=(12, 0))

        section("Startup")
        sign_in = row("Launch at sign-in", top=2)
        self._autostart = widgets.Toggle(sign_in, colours, autostart_enabled())
        self._autostart.pack(side="right")

        minimized = row("Start minimized", top=6)
        self._minimized = widgets.Toggle(minimized, colours, config.start_minimized)
        self._minimized.pack(side="right")

        widgets.Divider(body, colours).pack(fill="x", pady=(12, 0))

        section("Appearance")
        widgets.Label(body, colours, "Theme", size=12).pack(fill="x", pady=(0, 4))
        self._theme = widgets.ThemeCards(body, colours, config.theme, config.accent,
                                         command=self._theme_picked)
        self._theme.pack(anchor="w")

        accent = row("Accent color", top=8)
        self._accent = widgets.Swatches(accent, colours, config.accent, ACCENT_ORDER,
                                        command=self._accent_picked)
        self._accent.pack(side="right")

        widgets.Button(self.footer, colours, "Save", self.save, primary=True,
                       height=30, font_size=11).pack(side="right")
        widgets.Button(self.footer, colours, "Cancel", self.close, height=30,
                       font_size=11).pack(side="right", padx=(0, 8))

        if draft:
            self._restore(draft)

    # -- the draft the user is editing ------------------------------------
    def draft(self) -> dict:
        """What the screen holds right now, saved or not.

        The window is redrawn when a theme is picked, and this is what it is
        redrawn with, so a half-finished edit is not thrown away.
        """
        return {
            "speed_level": int(self._slider.get()),
            "theme": self._theme.theme,
            "accent": self._accent.value,
            "launch_at_login": bool(self._autostart.value),
            "start_minimized": bool(self._minimized.value),
            "toggle_hotkey": self._new_shortcut or self.config.toggle_hotkey,
        }

    def _restore(self, draft: dict) -> None:
        speed = draft.get("speed_level")
        if speed is not None:
            self._slider.set(int(speed))
            self._speed_value.set(int(speed))
        if draft.get("launch_at_login") is not None:
            self._autostart.set(bool(draft["launch_at_login"]))
        if draft.get("start_minimized") is not None:
            self._minimized.set(bool(draft["start_minimized"]))
        shortcut = draft.get("toggle_hotkey")
        if shortcut:
            self._chip.set_text(_pretty_combo(shortcut))
            if shortcut != self.config.toggle_hotkey:
                self._new_shortcut = shortcut
        if draft.get("theme"):
            self._theme.set(str(draft["theme"]), str(draft.get("accent") or self._accent.value))
        if draft.get("accent"):
            self._accent.set(str(draft["accent"]))

    def _theme_picked(self, theme: str, accent: str) -> None:
        """A theme card sets the theme; the accent row stays a separate choice."""
        self._theme.theme = theme
        self._preview(theme, self._accent.value)

    def _accent_picked(self, accent: str) -> None:
        """The accent dots recolour the app at once, like the theme cards."""
        self._accent.value = accent
        self._preview(self._theme.theme, accent)

    def _preview(self, theme: str, accent: str) -> None:
        if self._on_preview is not None:
            self._on_preview(theme, accent)

    def _capture(self) -> None:
        self._chip.set_text("Press a key...")
        self.window.bind("<Key>", self._captured)

    def _captured(self, event) -> None:
        from .keys import normalize

        name = normalize(getattr(event, "keysym", "") or "")
        if not name:
            return
        self.window.unbind("<Key>")
        self._chip.set_text(_pretty_combo(name))
        self._new_shortcut = name

    def save(self) -> None:
        data = self.config.to_dict()
        data.update(
            {
                "speed_level": self._slider.get(),
                "theme": self._theme.theme,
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
            "Press Ctrl+Alt+Q to quit at any time, then start the app again.",
        ),
        (
            "Windows says the app is a virus.",
            "The app is not signed, so Windows Defender sometimes flags it on first "
            "run. Click More info on the warning, then Run anyway. If Defender has "
            "already removed the file, open Windows Security, Virus and threat "
            "protection, Protection history, find the CursorisKey item, choose "
            "Actions and Allow on device. The folder build (the .zip) is a way round "
            "it if the single file keeps being removed.",
        ),
    )


class HelpWindow(_Window):
    def __init__(self, master, config: Config, colours, on_about, host=None, on_back=None):
        super().__init__(master, colours, "Help", 418, 442, self.close, host=host, on_back=on_back)
        tk = self._tk
        body = self.body
        entries = help_entries(_pretty_combo(config.toggle_hotkey))
        for index, (question, answer) in enumerate(entries):
            tk.Label(body, text=question, bg=colours["card"], fg=colours["text"],
                     font=widgets.font(12, "bold"), wraplength=380, justify="left",
                     anchor="w").pack(fill="x", pady=(0 if index == 0 else 12, 4))
            tk.Label(body, text=answer, bg=colours["card"], fg=colours["muted"],
                     font=widgets.font(11), wraplength=380, justify="left",
                     anchor="w").pack(fill="x")
        widgets.Link(self.footer, colours, "About CursorisKey", on_about).pack(side="left")
        widgets.Button(self.footer, colours, "Return", self.close, height=30,
                       font_size=11).pack(side="right")

    def close(self) -> None:
        self.back()


def about_rows(version: str) -> tuple:
    """The About screen's lines, with the real values from this build."""
    from .buildinfo import REPOSITORY, dates

    created, updated = dates()
    return (
        ("Company", "IGIFI IT"),
        ("Current version", version),
        ("Created", created),
        ("Last updated", updated),
        ("GitHub project link", REPOSITORY),
    )


class AboutWindow(_Window):
    def __init__(self, master, colours, version: str, host=None, on_back=None):
        super().__init__(master, colours, "About CursorisKey", 418, 442, self.close,
                         host=host, on_back=on_back)
        tk = self._tk
        body = self.body
        tk.Label(body, text="CursorisKey", bg=colours["card"], fg=colours["text"],
                 font=widgets.font(20, "bold"), anchor="w").pack(fill="x", pady=(4, 12))
        widgets.Divider(body, colours).pack(fill="x", pady=(0, 12))
        for label, value in about_rows(version):
            line = tk.Frame(body, bg=colours["card"])
            line.pack(fill="x", pady=6)
            tk.Label(line, text=label, bg=colours["card"], fg=colours["muted"], width=15,
                     anchor="w", font=widgets.font(11)).pack(side="left")
            is_link = str(value).startswith("http")
            shown = value.replace("https://", "").replace("http://", "") if is_link else value
            tk.Label(line, text=("%s  ↗" % shown) if is_link else value, bg=colours["card"],
                     fg=colours["accent"] if is_link else colours["text"], anchor="w",
                     font=widgets.font(10 if is_link else 11)).pack(side="left")
        widgets.Button(self.footer, colours, "Return", self.close, height=30,
                       font_size=11).pack(side="right")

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
