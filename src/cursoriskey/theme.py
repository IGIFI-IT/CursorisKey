"""Colours and the small shapes the design uses.

The light palette is taken pixel for pixel from the approved Figma screens; the
dark one is the same set turned down, so both themes share one structure.
"""

from __future__ import annotations

from typing import Dict

# The dots in the design: blue is the app's own colour, teal and red sit beside
# it on the Accent color row. Green, purple and yellow appear on the Theme row.
ACCENTS: Dict[str, str] = {
    "blue": "#284bcd",
    "teal": "#08bcaa",
    "red": "#d13c40",
    "green": "#21864c",
    "purple": "#7f49ce",
    "yellow": "#f1c536",
}

ACCENT_ORDER = ("blue", "teal", "red")

# Theme row: the two plain themes, then the same light theme wearing an accent.
THEMES = (
    ("light", "Light", "#ffffff", "#ffffff"),
    ("dark", "Dark", "#252b36", "#252b36"),
    ("green", "Green", "#f0f8f2", "#21864c"),
    ("purple", "Purple", "#f5f0fc", "#7f49ce"),
    ("red", "Red", "#fdf1f0", "#d13c40"),
    ("blue", "Blue", "#eef5ff", "#2864d8"),
    ("yellow", "Yellow", "#fff8e5", "#f1c536"),
)

LIGHT = {
    "window": "#f8f9fb",
    "header": "#f3f5f8",
    "card": "#ffffff",
    "card_tint": "#f1f4fd",
    "row_tint": "#f3f5f8",
    "text": "#181f30",
    "muted": "#7b8594",
    "faint": "#a7aeb8",
    "border": "#d7dde7",
    "line": "#e4e8ef",
    "accent": "#284bcd",
    "accent_hover": "#1f3fae",
    "accent_soft": "#e8edfb",
    "input": "#f3f5f8",
    "button": "#ffffff",
    "button_text": "#252b36",
    "button_hover": "#f3f5f8",
    "track": "#dae0ed",
    "toggle_off": "#d4dbe7",
    "knob": "#ffffff",
    "pill_off_bg": "#eceff4",
    "pill_off_fg": "#5a6472",
    "pill_on_bg": "#e6f6ec",
    "pill_on_fg": "#1f7a45",
    "dot_off": "#a7aeb8",
    "dot_on": "#1f9d55",
    "danger": "#d13c40",
}

DARK = {
    "window": "#16181e",
    "header": "#1d2027",
    "card": "#1d2027",
    "card_tint": "#232733",
    "row_tint": "#232733",
    "text": "#f2f4f8",
    "muted": "#9aa3b2",
    "faint": "#7c8594",
    "border": "#2e3440",
    "line": "#2a2f3a",
    "accent": "#5b7cf0",
    "accent_hover": "#4a6ce0",
    "accent_soft": "#26304d",
    "input": "#232733",
    "button": "#262b36",
    "button_text": "#f2f4f8",
    "button_hover": "#2e3440",
    "track": "#333a47",
    "toggle_off": "#3a4250",
    "knob": "#ffffff",
    "pill_off_bg": "#2a2f3a",
    "pill_off_fg": "#b6bdc9",
    "pill_on_bg": "#1d3a2a",
    "pill_on_fg": "#6fdc9b",
    "dot_off": "#7c8594",
    "dot_on": "#6fdc9b",
    "danger": "#ef6b60",
}


# A coloured theme is the light theme with the window washed in that colour.
# The design's cards carry these very tints, and the text stays the dark ink.
TINTS: Dict[str, str] = {
    "green": "#f0f8f2",
    "purple": "#f5f0fc",
    "red": "#fdf1f0",
    "blue": "#eef5ff",
    "yellow": "#fff8e5",
}

THEME_NAMES = ("light", "dark", "system") + tuple(TINTS)


def _blend(colour: str, other: str, amount: float) -> str:
    """Mix two #rrggbb colours: amount 0 keeps the first, 1 takes the second."""
    first = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    second = [int(other[i:i + 2], 16) for i in (1, 3, 5)]
    mixed = [round(a + (b - a) * amount) for a, b in zip(first, second)]
    return "#%02x%02x%02x" % tuple(mixed)


def palette(theme: str, accent: str = "blue", system_is_dark: bool = False) -> Dict[str, str]:
    """A whole colour table per theme. ``accent`` is ignored (old configs have it)."""
    name = (theme or "system").lower()
    if name == "system":
        name = "dark" if system_is_dark else "light"
    colours = dict(DARK if name == "dark" else LIGHT)
    colours.update(on_accent="#ffffff", highlight=colours["accent"] if name != "dark" else "#8da6ff")
    colours.setdefault("wave", colours["row_tint"])
    if name in TINTS:
        main = next(dot for key, _, _, dot in THEMES if key == name)
        deep = lambda amount: _blend("#000000", main, amount)
        pale = lambda amount: _blend(main, "#ffffff", amount)
        for key, amount in (("window", .24), ("header", .29), ("card", .24), ("card_tint", .40),
                            ("row_tint", .38), ("button", .36), ("button_hover", .45),
                            ("border", .66), ("line", .52), ("track", .55), ("toggle_off", .48),
                            ("pill_off_bg", .55), ("wave", .34)):
            colours[key] = deep(amount)
        colours.update(accent=main, highlight=pale(.55), text="#f4f7f5", button_text="#f4f7f5",
                       muted=pale(.68), faint=pale(.45), knob=pale(.85), pill_off_fg=pale(.8),
                       dot_off=pale(.6), pill_on_bg=pale(.82), pill_on_fg=deep(.4), dot_on=deep(.6))
        if name == "yellow":
            colours["on_accent"] = "#181f30"
    colours["name"] = name
    return colours


def detect_dark(preferred=None) -> bool:
    """Ask the desktop whether it prefers a dark theme, when it says so."""
    try:
        import subprocess

        if preferred is not None:
            return str(preferred).lower() == "dark"
        result = subprocess.run(
            ["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
            capture_output=True,
            text=True,
            timeout=2,
        )
        return "dark" in result.stdout.lower()
    except Exception:
        return False
