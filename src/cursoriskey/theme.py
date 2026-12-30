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


def palette(theme: str, accent: str, system_is_dark: bool = False) -> Dict[str, str]:
    """Return the colour table for a theme name.

    "system" follows the desktop, "light" and "dark" are the plain ones, and a
    colour name tints the window while keeping the light theme's text.
    """
    name = (theme or "system").lower()
    if name == "system":
        name = "dark" if system_is_dark else "light"
    if name in TINTS:
        tint = TINTS[name]
        accent = ACCENTS.get(name, ACCENTS["blue"])
        # The design's tints are almost white on their own, which is why picking
        # a theme looked like nothing happened. Pushing the tint towards the
        # theme's own colour makes the window itself change, and the card stays
        # a lighter shade of the same colour so it still reads as a card.
        window = _blend(tint, accent, 0.16)
        colours = dict(LIGHT)
        colours["window"] = window
        colours["header"] = window
        colours["card"] = _blend(window, "#ffffff", 0.62)
        colours["card_tint"] = _blend(window, "#ffffff", 0.76)
        colours["row_tint"] = _blend(window, "#ffffff", 0.86)
        colours["button"] = _blend(window, "#ffffff", 0.45)
        colours["line"] = _blend(window, "#ffffff", 0.55)
        colours["accent"] = ACCENTS.get(name, ACCENTS["blue"])
        colours["name"] = name
        return colours
    colours = dict(DARK if name == "dark" else LIGHT)
    colours["accent"] = ACCENTS.get((accent or "blue").lower(), ACCENTS["blue"])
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
