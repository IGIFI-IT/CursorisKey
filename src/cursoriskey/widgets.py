"""The pieces the design is built from, drawn to match the approved Figma.

Tk's own buttons and switches are rectangles with a 1990s bevel; the design is
rounded, flat and quiet. Everything here is therefore drawn on a small canvas:
a rounded rectangle, some text, and the mouse bindings that make it behave like
the control it looks like.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from typing import Callable, Optional

from .controls import slider_value

FONT = "Segoe UI"
FALLBACK = "Helvetica"


def font(size: int, weight: str = "normal") -> tuple:
    """The design's typeface, with a fallback for machines without it."""
    return (FONT, size, weight)


def rounded_rect(canvas, x0, y0, x1, y1, radius, **kwargs):
    """A rounded rectangle, drawn as two arcs at each end and a filled middle."""
    radius = max(0, min(radius, (x1 - x0) // 2, (y1 - y0) // 2))
    if radius == 0:
        return canvas.create_rectangle(x0, y0, x1, y1, **kwargs)
    points = [
        x0 + radius, y0, x1 - radius, y0, x1, y0,
        x1, y0 + radius, x1, y1 - radius, x1, y1,
        x1 - radius, y1, x0 + radius, y1, x0, y1,
        x0, y1 - radius, x0, y0 + radius, x0, y0,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)


class Button(tk.Canvas):
    """A flat button: primary (filled), plain (white with a border) or ghost."""

    def __init__(self, master, colours, text: str, command=None, primary: bool = False,
                 width: int = 0, height: int = 30, kind: str = "", glyph: str = "",
                 font_size: int = 12, min_width: int = 0, bg: Optional[str] = None):
        self.colours = colours
        self.kind = kind or ("primary" if primary else "plain")
        self.text = text
        self.glyph = glyph
        self.command = command
        self.font_size = font_size
        pad = 14
        measure = tkfont.Font(font=font(font_size, "bold" if self.kind == "primary" else "normal"))
        needed = measure.measure(text) + (measure.measure(glyph) + 8 if glyph else 0) + pad * 2
        if width:
            needed = max(needed, width * 9 + 16)
        needed = max(needed, min_width)
        super().__init__(master, width=needed, height=height, bg=bg or colours["card"],
                         highlightthickness=0, bd=0, cursor="hand2", takefocus=0)
        self.enabled = True
        self._hover = False
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self._draw()

    def place_in(self, master, bg: str):
        """Give the canvas the colour of whatever it sits on."""
        self.configure(bg=bg)
        return self

    def _colours_for_state(self):
        colours = self.colours
        if not self.enabled:
            # A disabled button keeps its shape and loses its voice.
            return colours["input"], colours["faint"], colours["border"]
        if self.kind == "primary":
            return (colours["accent_hover"] if self._hover else colours["accent"]), "#ffffff", ""
        if self.kind == "ghost":
            return "", colours["accent"], ""
        fill = colours["button_hover"] if self._hover else colours["button"]
        return fill, colours["button_text"], colours["border"]

    def _draw(self) -> None:
        self.delete("all")
        width = int(self["width"])
        height = int(self["height"])
        fill, text_colour, border = self._colours_for_state()
        if self.kind != "ghost":
            rounded_rect(self, 0, 0, width - 1, height - 1, 8, fill=fill,
                         outline=border or fill, width=1)
        label = self.text
        if self.glyph:
            label = "%s  %s" % (self.glyph, self.text)
        self.create_text(width / 2, height / 2, text=label, fill=text_colour,
                         font=font(self.font_size, "bold" if self.kind == "primary" else "normal"))

    def _enter(self, _event=None):
        self._hover = True
        self._draw()

    def _leave(self, _event=None):
        self._hover = False
        self._draw()

    def _press(self, _event=None):
        self._hover = True
        self._draw()

    def _release(self, _event=None):
        self._hover = False
        self._draw()
        if self.enabled and self.command is not None:
            self.command()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = bool(enabled)
        self.configure(cursor="hand2" if self.enabled else "arrow")
        self._draw()

    def configure_text(self, text: str) -> None:
        self.text = text
        self._draw()


# The old name, kept because the screens were written against it.
FlatButton = Button


class Link(tk.Label):
    """A blue text link, like "About CursorisKey" in the footer."""

    def __init__(self, master, colours, text: str, command, bg: Optional[str] = None):
        super().__init__(master, text=text, bg=bg or colours["card"], fg=colours["accent"],
                         font=font(11, "bold"), cursor="hand2")
        self.bind("<Button-1>", lambda _event: command())


class Header(tk.Frame):
    """The window header: icon, title, minimise and close, and drag to move."""

    HEIGHT = 44

    def __init__(self, master, window, colours, title: str, on_close: Callable[[], None],
                 on_minimise: Optional[Callable[[], None]] = None, icon_text: str = ""):
        super().__init__(master, bg=colours["header"], height=self.HEIGHT)
        self.pack_propagate(False)
        self.window = window
        self._drag = (0, 0)
        from . import artwork

        mark = artwork.photo("icon-32.png", master=self)
        if mark is not None:
            self.icon = tk.Label(self, image=mark, bg=colours["header"], bd=0)
        else:
            self.icon = tk.Label(self, text=icon_text or "▶", bg=colours["accent"], fg="#ffffff",
                                 font=font(9, "bold"), width=2)
        self.icon.pack(side="left", padx=(18, 10))

        self.title = tk.Label(self, text=title, bg=colours["header"], fg=colours["text"],
                              font=font(12, "bold"))
        self.title.pack(side="left")

        close = tk.Label(self, text="✕", bg=colours["header"], fg=colours["muted"],
                         font=font(11), cursor="hand2", padx=10)
        close.pack(side="right", padx=(0, 8))
        close.bind("<Button-1>", lambda _event: on_close())
        if on_minimise is not None:
            minimise = tk.Label(self, text="—", bg=colours["header"], fg=colours["muted"],
                                font=font(11), cursor="hand2", padx=10)
            minimise.pack(side="right")
            minimise.bind("<Button-1>", lambda _event: on_minimise())

        for widget in (self, self.title, self.icon):
            widget.bind("<ButtonPress-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._drag_to)

    def _start_drag(self, event):
        self._drag = (event.x_root - self.window.winfo_x(), event.y_root - self.window.winfo_y())

    def _drag_to(self, event):
        self.window.geometry("+%d+%d" % (event.x_root - self._drag[0], event.y_root - self._drag[1]))


class Pill(tk.Canvas):
    """The status pill: a dot and a word, green when running."""

    def __init__(self, master, colours, bg: Optional[str] = None):
        super().__init__(master, width=82, height=22, bg=bg or colours["card_tint"],
                         highlightthickness=0, bd=0)
        self.colours = colours
        self.set(False)

    def set(self, running: bool) -> None:
        colours = self.colours
        self.delete("all")
        fill = colours["pill_on_bg"] if running else colours["pill_off_bg"]
        text = colours["pill_on_fg"] if running else colours["pill_off_fg"]
        dot = colours["dot_on"] if running else colours["dot_off"]
        label = "Running" if running else "Stopped"
        width = tkfont.Font(font=font(10)).measure(label) + 34
        self.configure(width=width)
        rounded_rect(self, 0, 0, width - 1, 21, 11, fill=fill, outline=fill)
        self.create_oval(11, 8, 17, 14, fill=dot, outline=dot)
        self.create_text(23, 11, text=label, fill=text, font=font(10), anchor="w")


class Chip(tk.Canvas):
    """A small rounded label, such as the key name "F8"."""

    def __init__(self, master, colours, text: str, width: int = 4, height: int = 28,
                 bg: Optional[str] = None, font_size: int = 11):
        measure = tkfont.Font(font=font(font_size))
        needed = max(44, measure.measure(text) + 26)
        super().__init__(master, width=needed, height=height, bg=bg or colours["card"],
                         highlightthickness=0, bd=0)
        self.colours = colours
        self.text = text
        self.font_size = font_size
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        width = int(self["width"])
        height = int(self["height"])
        rounded_rect(self, 0, 0, width - 1, height - 1, 7, fill=self.colours["button"],
                     outline=self.colours["border"])
        self.create_text(width / 2, height / 2, text=self.text, fill=self.colours["button_text"],
                         font=font(self.font_size))

    def set_text(self, text: str) -> None:
        """Change the label, widening the chip so the whole text fits.

        A shortcut such as Ctrl+Shift+P is much wider than F8, and a chip that
        keeps its first width cuts it off.
        """
        self.text = text
        measure = tkfont.Font(font=font(self.font_size))
        needed = max(44, measure.measure(text) + 26)
        if int(self["width"]) != needed:
            self.configure(width=needed)
        self._draw()


class ArrowButton(tk.Canvas):
    """One of the four small arrow buttons in the "Move with the arrow keys" row."""

    def __init__(self, master, colours, glyph: str, command, bg: Optional[str] = None):
        super().__init__(master, width=27, height=27, bg=bg or colours["row_tint"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self.colours = colours
        self.glyph = glyph
        self.command = command
        self._hover = False
        self.bind("<Enter>", lambda _e: self._paint(True))
        self.bind("<Leave>", lambda _e: self._paint(False))
        self.bind("<Button-1>", lambda _e: self.command())
        self._paint(False)

    def _paint(self, hover: bool) -> None:
        self._hover = hover
        self.delete("all")
        fill = self.colours["accent_soft"] if hover else self.colours["button"]
        rounded_rect(self, 0, 0, 26, 26, 7, fill=fill, outline=self.colours["border"])
        self.create_text(13.5, 13.5, text=self.glyph, fill=self.colours["muted"], font=font(11))


class Toggle(tk.Canvas):
    """An on/off switch: a pill track with a white knob."""

    WIDTH, HEIGHT = 32, 18

    def __init__(self, master, colours, value: bool = False, command=None, bg: Optional[str] = None):
        super().__init__(master, width=self.WIDTH, height=self.HEIGHT, bg=bg or colours["card"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self.colours = colours
        self.value = bool(value)
        self.command = command
        self.bind("<Button-1>", self._toggle)
        self._draw()

    def _draw(self) -> None:
        self.delete("all")
        on = self.value
        track = self.colours["accent"] if on else self.colours["toggle_off"]
        rounded_rect(self, 0, 0, self.WIDTH - 1, self.HEIGHT - 1, 9, fill=track, outline=track)
        x = self.WIDTH - 9 if on else 9
        self.create_oval(x - 7, 2, x + 7, self.HEIGHT - 2, fill=self.colours["knob"],
                         outline=self.colours["knob"])

    def _toggle(self, _event=None) -> None:
        self.value = not self.value
        self._draw()
        if self.command is not None:
            self.command(self.value)

    def set(self, value: bool) -> None:
        self.value = bool(value)
        self._draw()

    def get(self) -> bool:
        return self.value


class Slider(tk.Canvas):
    """The speed slider: a thin track, a filled part and a round thumb.

    Dragging the thumb follows the mouse; a click on the track jumps there,
    which is what the design's slider looks like it should do.
    """

    HEIGHT = 20
    THUMB = 14

    def __init__(self, master, colours, value: int, command=None, bg: Optional[str] = None,
                 width: int = 240, label: bool = True):
        super().__init__(master, width=width, height=self.HEIGHT, bg=bg or colours["card"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self.colours = colours
        self.command = command
        self.value = int(value)
        self._dragging = False
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Configure>", lambda _event: self._draw())
        self._draw()

    def _value_at(self, x: int) -> int:
        return slider_value(x, max(1, self.winfo_width()), self.THUMB, 1, 10)

    def _press(self, event):
        self._dragging = True
        self._set_from(event.x)

    def _drag(self, event):
        if self._dragging:
            self._set_from(event.x)

    def _release(self, _event):
        self._dragging = False

    def _set_from(self, x: int) -> None:
        value = self._value_at(x)
        if value != self.value:
            self.value = value
            self._draw()
            if self.command is not None:
                self.command(value)

    def _draw(self) -> None:
        self.delete("all")
        width = max(1, self.winfo_width())
        middle = self.HEIGHT / 2
        span = max(1, width - self.THUMB)
        x = self.THUMB / 2 + span * ((self.value - 1) / 9.0)
        self.create_line(self.THUMB / 2, middle, width - self.THUMB / 2, middle,
                         fill=self.colours["track"], width=4, capstyle="round")
        self.create_line(self.THUMB / 2, middle, x, middle, fill=self.colours["accent"],
                         width=4, capstyle="round")
        self.create_oval(x - self.THUMB / 2, middle - self.THUMB / 2,
                         x + self.THUMB / 2, middle + self.THUMB / 2,
                         fill=self.colours["accent"], outline=self.colours["accent"])

    def get(self) -> int:
        return self.value

    def set(self, value: int) -> None:
        self.value = int(value)
        self._draw()


class ValueLabel(tk.Label):
    """The "5 / 10" that sits at the end of the slider."""

    def __init__(self, master, colours, value: int, bg: Optional[str] = None):
        super().__init__(master, text="%d / 10" % int(value), bg=bg or colours["card"],
                         fg=colours["muted"], font=font(11))
        self.colours = colours

    def set(self, value: int) -> None:
        self.configure(text="%d / 10" % int(value))


class ThemeCards(tk.Canvas):
    """The seven theme cards on the Settings screen."""

    CARD_W, CARD_H, GAP = 50, 40, 3

    def __init__(self, master, colours, theme: str, accent: str, command=None,
                 bg: Optional[str] = None):
        from .theme import THEMES

        self.options = THEMES
        width = len(THEMES) * self.CARD_W + (len(THEMES) - 1) * self.GAP
        super().__init__(master, width=width, height=self.CARD_H, bg=bg or colours["card"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self.colours = colours
        self.theme = theme
        self.accent = accent
        self.command = command
        self.bind("<Button-1>", self._clicked)
        self._draw()

    def _selected(self, name: str) -> bool:
        return self.theme == name

    def _draw(self) -> None:
        self.delete("all")
        for index, (name, label, card, dot) in enumerate(self.options):
            x = index * (self.CARD_W + self.GAP)
            selected = self._selected(name)
            edge = self.colours["accent"] if selected else self.colours["border"]
            rounded_rect(self, x, 0, x + self.CARD_W - 1, self.CARD_H - 1, 8,
                         fill=card, outline=edge, width=2 if selected else 1)
            ink = "#ffffff" if name == "dark" else "#252b36"
            self.create_text(x + self.CARD_W / 2, 12, text=label, fill=ink, font=font(10))
            self.create_oval(x + self.CARD_W / 2 - 6, 20, x + self.CARD_W / 2 + 6, 32,
                             fill=dot, outline=self.colours["border"] if dot == "#ffffff" else dot)

    def _clicked(self, event) -> None:
        index = int(event.x // (self.CARD_W + self.GAP))
        if 0 <= index < len(self.options):
            name = self.options[index][0]
            self.theme = name
            self._draw()
            if self.command is not None:
                self.command(self.theme, self.accent)

    def set(self, theme: str, accent: str) -> None:
        self.theme = theme
        self.accent = accent
        self._draw()


class Swatches(tk.Canvas):
    """The accent colour dots, with a tick on the chosen one."""

    SPACING = 30

    def __init__(self, master, colours, value: str, options, command=None,
                 bg: Optional[str] = None):
        width = len(options) * self.SPACING
        super().__init__(master, width=width, height=24, bg=bg or colours["card"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self.colours = colours
        self.command = command
        self.value = value
        self.options = tuple(options)
        self.bind("<Button-1>", self._clicked)
        self._draw()

    def _draw(self) -> None:
        from .theme import ACCENTS

        self.delete("all")
        for index, name in enumerate(self.options):
            cx = 12 + index * self.SPACING
            colour = ACCENTS.get(name, "#284bcd")
            self.create_oval(cx - 10, 2, cx + 10, 22, fill=colour, outline=colour)
            if name == self.value:
                self.create_text(cx, 12, text="✓", fill="#ffffff", font=font(10, "bold"))

    def _clicked(self, event) -> None:
        index = int(event.x // self.SPACING)
        if 0 <= index < len(self.options):
            self.value = self.options[index]
            self._draw()
            if self.command is not None:
                self.command(self.value)

    def set(self, value: str) -> None:
        self.value = value
        self._draw()


class Section(tk.Label):
    """The small heading above a group of settings."""

    def __init__(self, master, colours, text: str, bg: Optional[str] = None):
        super().__init__(master, text=text, bg=bg or colours["card"], fg=colours["muted"],
                         font=font(11, "bold"), anchor="w")


class Label(tk.Label):
    """A normal label in the design's type."""

    def __init__(self, master, colours, text: str, size: int = 12, weight: str = "normal",
                 fg: Optional[str] = None, bg: Optional[str] = None, anchor: str = "w"):
        super().__init__(master, text=text, bg=bg or colours["card"],
                         fg=fg or colours["text"], font=font(size, weight), anchor=anchor)


class Divider(tk.Frame):
    """A one pixel line between rows."""

    def __init__(self, master, colours, bg: Optional[str] = None):
        super().__init__(master, height=1, bg=colours["line"])
