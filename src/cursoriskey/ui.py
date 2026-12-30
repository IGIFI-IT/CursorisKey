"""Four 420x357 screens drawn from the Figma frames, coordinate for coordinate."""

from __future__ import annotations

import io
import logging
import math
import queue
import sys
import time
import webbrowser
from typing import Callable, Optional

from PIL import Image, ImageDraw

from . import __version__
from .autostart import is_enabled as autostart_enabled, set_enabled as set_autostart
from .config import Config, config_path, save, speed_for_level
from .controls import slider_value
from .theme import THEMES, _blend, detect_dark, palette
from . import artwork, winstyle, winwindow

LOGGER = logging.getLogger(__name__)
_STARTED_AT = time.monotonic()
W, H = 420, 357
FONT = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"


def _sharp_text() -> None:
    """Without this Windows stretches the window as a bitmap, which blurs it."""
    if not sys.platform.startswith("win"):
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        LOGGER.info("could not set DPI awareness", exc_info=True)


class Ui:
    def __init__(self, config: Config, session, on_apply: Optional[Callable] = None,
                 on_quit: Optional[Callable] = None, path=None,
                 version: str = __version__, close_to_tray: bool = False):
        self.config, self.session = config, session
        self.on_apply, self.on_quit = on_apply, on_quit
        self.path, self.version = path, version
        self.close_to_tray = bool(close_to_tray)
        self.available = False
        self.wake_requested = lambda: False
        self._root = self._canvas = None
        self._queue: "queue.Queue" = queue.Queue()
        self._active = self._capturing = self._animating = False
        self._capture_mods = set()
        self._screen, self._chip_text, self._k = "main", None, 1.0
        self._images, self._knobs, self._dragging = {}, {}, False
        self._colours = self._palette()

    def _palette(self):
        return palette(self.config.theme, self.config.accent, detect_dark())

    def start(self) -> bool:
        try:
            import tkinter as tk
            _sharp_text()
            root = tk.Tk()
        except Exception as exc:  # pragma: no cover - depends on the machine
            LOGGER.warning("could not open a window (%s)", exc)
            return False
        self._tk, self._root = tk, root
        root.withdraw()
        root.title("CursorisKey")
        icon = artwork.photo("icon-32.png", master=root)
        if icon is not None:
            root.iconphoto(True, icon)
        self._icon = icon
        self._k = max(1.0, root.winfo_fpixels("1i") / 96.0)
        root.overrideredirect(True)
        width, height = self._px(W), self._px(H)
        root.geometry("%dx%d+%d+%d" % (width, height, (root.winfo_screenwidth() - width) // 2,
                                       (root.winfo_screenheight() - height) // 2))
        self._canvas = self._draw("main")
        self._canvas.place(x=0, y=0)
        self.available = True
        self.show()
        LOGGER.info("window shown %.2f s after start", time.monotonic() - _STARTED_AT)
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
        """Show the window with its taskbar button, in front of other windows."""
        root = self._root
        if root is None:
            return
        root.withdraw()
        root.update_idletasks()
        # The style must be set while hidden: the taskbar reads it on show.
        winstyle.apply_style(root, winwindow.with_appwindow)
        root.deiconify()
        winstyle.restore(root)
        root.attributes("-topmost", True)
        root.lift()
        root.focus_force()
        root.after(250, lambda: self._root and root.attributes("-topmost", False))

    def hide(self) -> None:
        if self._root is not None:
            self._root.withdraw()

    def quit(self) -> None:
        (self.on_quit or self.stop)()

    def set_active(self, active: bool) -> None:
        self._queue.put(("active", bool(active)))

    def open_settings(self) -> None:
        self._queue.put(("settings", None))

    def toggle_mode(self) -> None:
        self._queue.put(("toggle", None))

    def close_window(self) -> None:
        if self.close_to_tray:
            self.hide()
        else:
            self.quit()

    def minimise(self) -> None:
        """To the taskbar, so the icon stays visible."""
        if self._root is None or winstyle.minimise(self._root):
            return
        self.hide() if self.close_to_tray else self.quit()

    # -- drawing -----------------------------------------------------------
    def _px(self, value) -> int:
        return int(round(value * self._k))

    def _image(self, key, size, paint):
        """A shape drawn 4x larger and shrunk, so its edges are smooth."""
        if key not in self._images:
            if len(self._images) > 600:  # colour fades make many; start again
                self._images.clear()
            big = Image.new("RGBA", (size[0] * 4, size[1] * 4))
            paint(ImageDraw.Draw(big))
            data = io.BytesIO()
            big.resize(size, Image.LANCZOS).save(data, "PNG")
            self._images[key] = self._tk.PhotoImage(master=self._root, data=data.getvalue())
        return self._images[key]

    def _place(self, c, x, y, image, tags):
        c.create_image(x, y, image=image, anchor="nw", tags=tags)
        c.images.append(image)

    def _box(self, c, x, y, w, h, r, fill, outline=None, tags=""):
        size = (max(1, self._px(w)), max(1, self._px(h)))
        radius, line = self._px(r) * 4, max(4, self._px(1) * 4)
        image = self._image(("box", size, radius, fill, outline), size, lambda d: d.rounded_rectangle(
            (0, 0, size[0] * 4 - 1, size[1] * 4 - 1), radius, fill=fill,
            outline=outline or fill, width=line))
        self._place(c, self._px(x), self._px(y), image, tags)

    def _text(self, c, x, y, text, size=13, fill=None, bold=False, anchor="w", width=0, tags=""):
        return c.create_text(self._px(x), self._px(y), text=text, anchor=anchor, tags=tags,
                             fill=fill or self._colours["text"], width=self._px(width),
                             font=(FONT, -self._px(size), "bold" if bold else "normal"))

    def _oval(self, c, x, y, d, fill, outline="", tags=""):
        size = (max(1, self._px(d)),) * 2
        image = self._image(("oval", size, fill, outline), size, lambda draw: draw.ellipse(
            (0, 0, size[0] * 4 - 1, size[1] * 4 - 1), fill=fill,
            outline=outline or fill, width=max(4, self._px(1) * 4)))
        self._place(c, self._px(x), self._px(y), image, tags)

    def _line(self, c, y):
        c.create_line(self._px(17), self._px(y), self._px(403), self._px(y), fill=self._colours["line"])

    def _click(self, c, tag, action):
        c.tag_bind(tag, "<Button-1>", lambda _e: None if self._animating else action())
        c.tag_bind(tag, "<Enter>", lambda _e: c.configure(cursor="hand2"))
        c.tag_bind(tag, "<Leave>", lambda _e: c.configure(cursor=""))

    def _button(self, c, x, y, w, h, label, action, tag, fill=None, ink=None, outline=None):
        col = self._colours
        self._box(c, x, y, w, h, 7, fill or col["button"], outline or col["border"], tag)
        self._text(c, x + w / 2, y + h / 2, label, 13, ink or col["button_text"], True, "center", tags=tag)
        if action:
            self._click(c, tag, action)

    def _draw(self, screen):
        c = self._tk.Canvas(self._root, width=self._px(W), height=self._px(H),
                            highlightthickness=0, bd=0)
        c.bind("<B1-Motion>", self._speed_drag)
        c.bind("<ButtonRelease-1>", self._speed_end)
        self._paint(c, screen)
        return c

    def _paint(self, c, screen):
        col = self._colours
        c.delete("all")
        c.images = []
        c.configure(bg=col["window"])
        c.create_rectangle(0, 0, self._px(W), self._px(43), fill=col["header"], outline="", tags="drag")
        self._waves(c, col)
        title = {"main": "Main Page", "about": "About CursorisKey"}.get(screen, screen.title())
        self._text(c, 15, 22, title, 14, bold=True, tags="drag")
        for tag, x, glyph, action in (("min", 362, "\u2013", self.minimise), ("close", 392, "\u2715", self.close_window)):
            self._box(c, x - 13, 9, 26, 26, 6, col["header"], tags=tag)
            self._text(c, x, 22, glyph, 14, col["muted"], anchor="center", tags=tag)
            self._click(c, tag, action)
        c.tag_bind("drag", "<ButtonPress-1>", self._grab)
        c.tag_bind("drag", "<B1-Motion>", self._move)
        getattr(self, "_screen_" + screen)(c, col)
        if screen != "main":
            self._button(c, 17, 316, 63, 30, "Return", lambda: self._go("main", -1), "back")
        c.create_rectangle(0, 0, self._px(W) - 1, self._px(H) - 1, outline=col["border"])

    def _waves(self, c, col):
        for points, fill in (((0, 300, 110, 322, 230, 338, 330, 296, 420, 275), col["wave"]),
                             ((0, 345, 150, 352, 260, 322, 350, 312, 420, 310), col["header"])):
            shape = [self._px(v) for v in points + (420, 357, 0, 357)]
            c.create_polygon(shape, smooth=True, fill=fill, outline=col["line"])

    def _screen_main(self, c, col):
        on = self._active
        self._box(c, 17, 59, 386, 105, 10, col["card_tint"], col["line"])
        self._text(c, 30, 83, "Cursor control", 14, bold=True)
        self._box(c, 312, 72, 78, 23, 6, col["pill_on_bg" if on else "pill_off_bg"])
        self._oval(c, 320, 80.5, 6, col["dot_on" if on else "dot_off"])
        self._text(c, 332, 83.5, "Running" if on else "Stopped", 12, col["pill_on_fg" if on else "pill_off_fg"], True)
        self._button(c, 30, 107, 247, 44, "\u25b6  Start", None if on else self._start, "start",
                     col["track" if on else "accent"], col["muted"] if on else col["on_accent"],
                     col["track" if on else "accent"])
        self._button(c, 285, 107, 105, 44, "\u25a0  Stop", self._stop if on else None, "stop",
                     ink=None if on else col["muted"])
        self._text(c, 17, 189.5, "Activation shortcut")
        label = self._chip_text or _pretty_combo(self.config.toggle_hotkey)
        width = 38 if len(label) <= 3 else min(190, 16 + 9 * len(label))
        self._button(c, 326 - width, 176, width, 27, label, None, "chip")
        self._button(c, 333, 176, 70, 27, "Change", self._capture_shortcut, "change")
        self._line(c, 212)
        self._text(c, 17, 232, "Cursor speed")
        self._slider(c)
        c.tag_bind("speed", "<ButtonPress-1>", self._speed_start)
        self._box(c, 17, 256, 386, 34, 8, col["row_tint"])
        self._text(c, 26, 273, "Move with the arrow keys", 12, col["muted"])
        for x, arrow in zip((290, 317, 344, 371), "\u2190\u2191\u2193\u2192"):
            self._button(c, x, 262, 23, 22, arrow, None, "arrow", ink=col["muted"])
        self._text(c, 28, 331, "About CursorisKey", 13, col["highlight"], True, tags="about")
        self._click(c, "about", lambda: self._go("about"))
        self._button(c, 227, 316, 95, 30, "\u2699  Settings", lambda: self._go("settings"), "settings")
        self._button(c, 330, 316, 73, 30, "?  Help", lambda: self._go("help"), "help")

    def _slider(self, c):
        col, level = self._colours, self.config.speed_level
        c.delete("speed")
        x = 109 + (level - 1) / 9 * 240 + 7
        self._box(c, 109, 224, 254, 16, 0, col["window"], tags="speed")
        self._box(c, 109, 230, 254, 4, 2, col["track"], tags="speed")
        self._box(c, 109, 230, x - 109, 4, 2, col["accent"], tags="speed")
        self._oval(c, x - 7, 225, 14, col["accent"], col["knob"], "speed")
        self._text(c, 403, 232, "%d / 10" % level, 12, col["muted"], anchor="e", tags="speed")

    def _speed_start(self, event):
        self._dragging = True
        self._speed_drag(event)

    def _speed_end(self, _event):
        self._dragging = False

    def _speed_drag(self, event):
        if not self._dragging or self._animating:
            return
        level = slider_value(event.x - self._px(109), self._px(254), self._px(14), 1, 10)
        if level != self.config.speed_level:
            self._change(speed_level=level)
            self._slider(event.widget)

    def _screen_settings(self, c, col):
        self._line(c, 56)
        self._box(c, 9, 63, 402, 25, 8, col["card_tint"], col["line"])
        self._box(c, 9, 152, 402, 24, 8, col["card_tint"], col["line"])
        self._text(c, 17, 75, "Startup", 12, col["highlight"], True)
        for y, label, key, value in ((100, "Launch at sign-in", "launch_at_login", autostart_enabled()),
                                     (125, "Start minimized", "start_minimized", self.config.start_minimized)):
            self._text(c, 17, y, label)
            on = self._knobs.get(key, float(value))
            self._box(c, 371, y - 9, 32, 18, 9, _blend(col["toggle_off"], col["accent"], on), tags=key)
            self._oval(c, 373 + 14 * on, y - 7, 14, col["knob"], tags=key)
            self._click(c, key, lambda k=key, v=value: self._flip(k, v))
        self._line(c, 144)
        self._text(c, 17, 164, "Appearance", 12, col["highlight"], True)
        self._text(c, 17, 188, "Theme")
        for i, (name, label, _fill, dot) in enumerate(THEMES):
            x = 17 + i * 56
            chosen = col["name"] == name
            if chosen:  # a two-pixel ring in the theme's highlight colour
                self._box(c, x - 1, 204, 52, 56, 8, col["highlight"], tags=name)
                self._box(c, x + 1, 206, 48, 52, 6, col["card_tint"], tags=name)
            else:  # every card follows the theme in use
                self._box(c, x, 205, 50, 54, 7, col["button"], col["border"], name)
            self._text(c, x + 25, 221, label, 11, col["text"], chosen, "center", tags=name)
            self._oval(c, x + 17, 235, 16, {"light": "#ffffff", "dark": "#0b0c0f"}.get(name, dot),
                       col["muted"] if name in ("light", "dark") else "", name)
            self._click(c, name, lambda n=name: self._pick(n))

    def _screen_help(self, c, col):
        entries = help_entries(_pretty_combo(self.config.toggle_hotkey))
        for (question, answer), y in zip(entries, (66, 144, 222)):
            self._text(c, 17, y, question, 13, bold=True)
            self._text(c, 17, y + 12, answer, 12, col["muted"], anchor="nw", width=390)
        self._line(c, 123)
        self._line(c, 201)

    def _screen_about(self, c, col):
        self._text(c, 17, 71, "CursorisKey", 20, bold=True)
        self._line(c, 95)
        for i, (label, value) in enumerate(about_rows(self.version)):
            y = 116 + i * 24
            link = str(value).startswith("http")
            self._text(c, 17, y, label, 12, col["muted"])
            self._text(c, 149, y, value.split("//")[-1] + "  \u2197" if link else value,
                       11 if link else 12, col["highlight"] if link else None, tags="repo" if link else "")
            if link:
                self._click(c, "repo", lambda url=value: webbrowser.open(url))

    # -- moving between screens ---------------------------------------------
    def _go(self, screen, direction=1):
        if self._root is None or self._animating:
            return
        if self._capturing:
            self._stop_capture()
        self._chip_text = None
        self._screen = screen
        old, new = self._canvas, self._draw(screen)
        self._canvas, self._animating = new, True
        width, steps = self._px(W), 12

        def step(i=1):
            eased = 1 - (1 - i / steps) ** 3
            new.place(x=int(direction * width * (1 - eased)), y=0)
            old.place(x=int(-direction * width * eased), y=0)
            if i < steps:
                self._root.after(14, step, i + 1)
            else:
                old.destroy()
                self._animating = False
                if self._screen != "main" or screen == "main":
                    self._redraw()

        step()

    def _redraw(self):
        if self._root is None or self._animating:
            return
        old, self._canvas = self._canvas, self._draw(self._screen)
        self._canvas.place(x=0, y=0)
        if old is not None:
            old.destroy()

    def _grab(self, event):
        self._drag = (event.x_root - self._root.winfo_x(), event.y_root - self._root.winfo_y())

    def _move(self, event):
        self._root.geometry("+%d+%d" % (event.x_root - self._drag[0], event.y_root - self._drag[1]))

    def _chip(self, text):
        self._chip_text = text
        if self._screen == "main":
            self._redraw()

    def _change(self, **values):
        config, _ = Config.from_dict({**self.config.to_dict(), **values}, platform=sys.platform)
        self._save(config, [], autostart="launch_at_login" in values)

    def _save(self, config, warnings, autostart=False) -> None:
        self.config = config
        try:
            save(config, self.path or config_path())
        except OSError as exc:
            LOGGER.warning("could not write the config file: %s", exc)
        if autostart:
            ok, message = set_autostart(config.launch_at_login)
            if not ok:
                LOGGER.warning("start at sign-in: %s", message)
        if self.on_apply is not None:
            self.on_apply(config)

    def _retheme(self):
        self._colours = self._palette()
        self._redraw()

    def _animate(self, frame, done, steps=12):
        self._animating = True

        def step(i=1):
            if self._root is None:
                return
            frame((1 - math.cos(math.pi * i / steps)) / 2)  # ease in and out
            self._paint(self._canvas, self._screen)
            if i < steps:
                self._root.after(15, step, i + 1)
            else:
                done()
                self._animating = False
                self._paint(self._canvas, self._screen)

        step()

    def _pick(self, name):
        """Fade every colour from the old theme to the new one."""
        old = self._colours
        self._change(theme=name)
        new = self._palette()

        def frame(t):
            self._colours = {k: _blend(old.get(k, v), v, t) if str(v).startswith("#") else v
                             for k, v in new.items()}

        self._animate(frame, lambda: setattr(self, "_colours", new))

    def _flip(self, key, value):
        self._change(**{key: not value})

        def frame(t):
            self._knobs[key] = 1 - t if value else t

        self._animate(frame, self._knobs.clear, 9)

    def _start(self):
        self.session.set_active(True)

    def _stop(self):
        self.session.set_active(False)

    def _capture_shortcut(self) -> None:
        if self._root is None:
            return
        self._capturing = True
        self._capture_mods = set()
        self._chip("Press a key…")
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
        code = getattr(event, "keycode", 0)
        if sys.platform.startswith("win") and (0x30 <= code <= 0x39 or 0x41 <= code <= 0x5A):
            name = chr(code).lower()
        if not name:
            return
        if name in MODIFIER_ALIASES.values():
            self._capture_mods.add(name)
            self._chip(_pretty_combo(compose_combo(self._capture_mods, "…")))
            return
        if name == "esc" and not self._capture_mods:
            self._stop_capture()
            self._chip(_pretty_combo(self.config.toggle_hotkey))
            return
        try:
            combo = compose_combo(self._capture_mods, name)
        except ValueError as exc:
            self._chip(str(exc))
            return
        problem = combo_problem(combo, reserved=[self.config.quit_hotkey])
        if problem:
            self._chip(problem)
            self._capture_mods = set()
            return
        self._stop_capture()
        self._chip(_pretty_combo(combo))
        self.config, _ = Config.from_dict(
            {**self.config.to_dict(), "toggle_hotkey": combo}, platform=sys.platform
        )
        self._save(self.config, [])

    def _drain(self) -> None:
        try:
            while True:
                kind, value = self._queue.get_nowait()
                if kind == "active":
                    self._apply_state(value)
                elif kind == "settings":
                    self.show()
                    if self._screen != "settings":
                        self._go("settings")
                elif kind == "toggle":
                    self.session.toggle()
        except queue.Empty:
            pass
        except Exception:  # pragma: no cover
            LOGGER.exception("window update failed")
        if self._root is not None:
            if self.wake_requested():
                self.show()
            self._root.after(50, self._drain)

    def _apply_state(self, active: bool) -> None:
        self._active = bool(active)
        if self._screen == "main":
            self._redraw()


def help_entries(shortcut: str) -> tuple:
    """The Help window's questions and answers, for the shortcut in use."""
    return (
        (
            "How do I start or stop cursor control?",
            "Click Start or press %s, then use the arrow keys to move the pointer, "
            "same to stop cursor control." % shortcut,
        ),
        (
            "How do I change the shortcut?",
            "Click Change next to Activation shortcut and press the new key combination.",
        ),
        (
            "How do I adjust cursor speed?",
            "Drag the Cursor speed slider left to slow down or right to speed up.",
        ),
    )


def about_rows(version: str) -> tuple:
    """The About screen's lines, with the real values from this build."""
    from .buildinfo import REPOSITORY

    return (
        ("Company", "IGIFI IT"),
        ("Current version", version),
        ("Created", "28.12.2026"),
        ("Version uploaded", "30.12.2026"),
        ("GitHub project link", REPOSITORY),
    )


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
