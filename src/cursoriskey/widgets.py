"""The small pieces the design asks for: header, pill, buttons, chips, slider."""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from .controls import slider_value


class Header(tk.Frame):
    """The window header: icon, title, minimise and close, and drag to move."""

    def __init__(self, master, window, colours, title: str, on_close: Callable[[], None],
                 on_minimise: Optional[Callable[[], None]] = None, icon_text: str = "▶"):
        super().__init__(master, bg=colours["header"])
        self.window = window
        self._drag = (0, 0)
        from . import artwork

        mark = artwork.photo("icon-32.png", master=self)
        if mark is not None:
            self.icon = tk.Label(self, image=mark, bg=colours["header"], bd=0)
        else:
            self.icon = tk.Label(
                self,
                text=icon_text,
                bg=colours["accent"],
                fg="#ffffff",
                width=2,
                font=("Helvetica", 9, "bold"),
            )
        self.icon.pack(side="left", padx=(12, 8), pady=10)
        self.title = tk.Label(self, text=title, bg=colours["header"], fg=colours["text"],
                              font=("Helvetica", 11, "bold"))
        self.title.pack(side="left")

        close = tk.Button(
            self, text="✕", command=on_close, bd=0, relief="flat",
            bg=colours["header"], fg=colours["muted"], activebackground=colours["header"],
            font=("Helvetica", 11), cursor="hand2", padx=10,
        )
        close.pack(side="right")
        if on_minimise is not None:
            minimise = tk.Button(
                self, text="—", command=on_minimise, bd=0, relief="flat",
                bg=colours["header"], fg=colours["muted"], activebackground=colours["header"],
                font=("Helvetica", 11), cursor="hand2", padx=10,
            )
            minimise.pack(side="right")

        for widget in (self, self.title):
            widget.bind("<ButtonPress-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._drag_to)

    def _start_drag(self, event):
        self._drag = (event.x_root - self.window.winfo_x(), event.y_root - self.window.winfo_y())

    def _drag_to(self, event):
        self.window.geometry("+%d+%d" % (event.x_root - self._drag[0], event.y_root - self._drag[1]))


class Pill(tk.Label):
    """The status pill: a dot and a word, green when running."""

    def __init__(self, master, colours):
        super().__init__(master, bg=colours["pill_off_bg"], fg=colours["pill_off_fg"],
                         font=("Helvetica", 9), padx=10, pady=3)
        self.colours = colours
        self.set(False)

    def set(self, running: bool) -> None:
        colours = self.colours
        if running:
            self.configure(text="●  Running", bg=colours["pill_on_bg"], fg=colours["pill_on_fg"])
        else:
            self.configure(text="●  Stopped", bg=colours["pill_off_bg"], fg=colours["pill_off_fg"])


class FlatButton(tk.Button):
    """A flat button; primary buttons carry the accent colour."""

    def __init__(self, master, colours, text: str, command, primary: bool = False, width: int = 0):
        if primary:
            bg, fg, active = colours["accent"], "#ffffff", colours["accent"]
        else:
            bg, fg, active = colours["button"], colours["button_text"], colours["input"]
        super().__init__(
            master, text=text, command=command, bd=0, relief="flat", bg=bg, fg=fg,
            activebackground=active, activeforeground=fg, font=("Helvetica", 10),
            padx=14, pady=7, cursor="hand2", highlightthickness=1,
            highlightbackground=colours["border"], highlightcolor=colours["border"],
        )
        if width:
            self.configure(width=width)


class Chip(tk.Label):
    """A small rounded-looking key label, such as F8 or an arrow."""

    def __init__(self, master, colours, text: str, width: int = 4):
        super().__init__(
            master, text=text, bg=colours["input"], fg=colours["text"],
            font=("Helvetica", 9), padx=8, pady=4, width=width,
            highlightthickness=1, highlightbackground=colours["border"],
        )


class Toggle(tk.Canvas):
    """An on/off switch drawn on a canvas, like the design's two toggles."""

    WIDTH, HEIGHT = 38, 20

    def __init__(self, master, colours, value: bool = False, command=None):
        super().__init__(master, width=self.WIDTH, height=self.HEIGHT, bg=colours["card"],
                         highlightthickness=0, cursor="hand2")
        self.colours = colours
        self.value = bool(value)
        self.command = command
        self.bind("<Button-1>", self._toggle)
        self._draw()

    def _draw(self) -> None:
        """Draw the switch so both states read clearly on either theme.

        The knob is white, so it gets a border: without one a white knob on a
        white card looks like a switch with a piece missing.
        """
        self.delete("all")
        on = self.value
        track = self.colours["accent"] if on else self.colours["input"]
        edge = self.colours["border"]
        knob = "#ffffff"
        self.create_oval(0, 2, 16, 18, fill=track, outline=track)
        self.create_oval(22, 2, 38, 18, fill=track, outline=track)
        self.create_rectangle(8, 2, 30, 18, fill=track, outline=track)
        x = 22 if on else 2
        self.create_oval(x, 1, x + 18, 19, fill=knob, outline=edge)

    def _toggle(self, _event=None) -> None:
        self.value = not self.value
        self._draw()
        if self.command is not None:
            self.command(self.value)

    def set(self, value: bool) -> None:
        self.value = bool(value)
        self._draw()


class Slider(tk.Frame):
    """A slider from 1 to 10 with the current value shown as "5 / 10"."""

    SLIDER_LENGTH = 18

    def __init__(self, master, colours, value: int, command=None):
        super().__init__(master, bg=colours["card"])
        self.colours = colours
        self.command = command
        self.var = tk.IntVar(value=int(value))
        self.scale = tk.Scale(
            self, from_=1, to=10, orient="horizontal", variable=self.var, showvalue=False,
            bg=colours["card"], fg=colours["text"], troughcolor=colours["input"],
            activebackground=colours["accent"], highlightthickness=0, bd=0, sliderlength=18,
            width=6, command=self._changed,
        )
        self.scale.pack(side="left", fill="x", expand=True)
        # Tk's own press-and-drag moves the thumb, which is what people expect;
        # a plain click is turned into a jump on release instead, so the drag
        # never gets cut off by our own binding.
        self._press_x = None
        self.scale.bind("<ButtonPress-1>", self._remember_press)
        self.scale.bind("<ButtonRelease-1>", self._jump)
        self.label = tk.Label(self, text="%d / 10" % self.var.get(), bg=colours["card"],
                              fg=colours["muted"], font=("Helvetica", 9), width=6, anchor="w")
        self.label.pack(side="left", padx=(8, 0))

    def _remember_press(self, event):
        self._press_x = event.x
        return None  # let Tk start its own drag

    def _jump(self, event):
        """A click (not a drag) on the track goes straight to that value."""
        start = self._press_x
        self._press_x = None
        if start is None or abs(event.x - start) > 3:
            return None
        width = max(1, self.scale.winfo_width())
        value = slider_value(event.x, width, self.SLIDER_LENGTH, 1, 10)
        if value != self.get():
            self.var.set(value)
            self._changed()
        return None

    def _changed(self, _value=None) -> None:
        self.label.configure(text="%d / 10" % self.var.get())
        if self.command is not None:
            self.command(self.var.get())

    def get(self) -> int:
        return int(self.var.get())

    def set(self, value: int) -> None:
        self.var.set(int(value))
        self._changed()


class Segmented(tk.Frame):
    """Light / Dark / System style segmented control."""

    def __init__(self, master, colours, options, value: str, command=None):
        super().__init__(master, bg=colours["input"])
        self.colours = colours
        self.command = command
        self.value = value
        self.buttons = {}
        for name in options:
            button = tk.Button(
                self, text=name.capitalize(), bd=0, relief="flat", font=("Helvetica", 9),
                padx=12, pady=4, cursor="hand2", command=lambda n=name: self.set(n, fire=True),
            )
            button.pack(side="left", padx=1, pady=1)
            self.buttons[name] = button
        self._paint()

    def _paint(self) -> None:
        for name, button in self.buttons.items():
            selected = name == self.value
            button.configure(
                bg=self.colours["card"] if selected else self.colours["input"],
                fg=self.colours["text"] if selected else self.colours["muted"],
                activebackground=self.colours["card"],
            )

    def set(self, value: str, fire: bool = False) -> None:
        self.value = value
        self._paint()
        if fire and self.command is not None:
            self.command(value)


class Swatches(tk.Frame):
    """The four accent colour circles."""

    def __init__(self, master, colours, value: str, options, command=None):
        super().__init__(master, bg=colours["card"])
        self.colours = colours
        self.command = command
        self.value = value
        self.options = options
        self._canvas = tk.Canvas(self, width=len(options) * 28, height=22, bg=colours["card"],
                                 highlightthickness=0, cursor="hand2")
        self._canvas.pack()
        self._canvas.bind("<Button-1>", self._clicked)
        self._draw()

    def _draw(self) -> None:
        from .theme import ACCENTS

        self._canvas.delete("all")
        for index, name in enumerate(self.options):
            x = 11 + index * 28
            colour = ACCENTS[name]
            self._canvas.create_oval(x - 8, 3, x + 8, 19, fill=colour, outline=colour)
            if name == self.value:
                self._canvas.create_text(x, 11, text="✓", fill="#ffffff", font=("Helvetica", 9, "bold"))

    def _clicked(self, event) -> None:
        index = int(event.x // 28)
        if 0 <= index < len(self.options):
            self.value = self.options[index]
            self._draw()
            if self.command is not None:
                self.command(self.value)

    def set(self, value: str) -> None:
        self.value = value
        self._draw()
