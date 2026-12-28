"""Colours for the light and dark themes, with the four accent colours.

The design has Light, Dark and System themes and four accent colours; this
module turns that into plain colour strings the widgets can use.
"""

from __future__ import annotations

from typing import Dict

ACCENTS: Dict[str, str] = {
    "blue": "#2f5fe0",
    "green": "#1f9d55",
    "purple": "#7a4fd6",
    "magenta": "#c0338c",
}

ACCENT_ORDER = ("blue", "green", "purple", "magenta")

LIGHT = {
    "window": "#f4f5f7",
    "card": "#ffffff",
    "header": "#ffffff",
    "text": "#16181d",
    "muted": "#6b7280",
    "border": "#e3e5ea",
    "input": "#f1f2f5",
    "button": "#ffffff",
    "button_text": "#16181d",
    "pill_off_bg": "#e8eaef",
    "pill_off_fg": "#4b5563",
    "pill_on_bg": "#e2f4e8",
    "pill_on_fg": "#1f7a45",
    "danger": "#c0362c",
}

DARK = {
    "window": "#15171b",
    "card": "#1e2127",
    "header": "#1e2127",
    "text": "#f2f3f5",
    "muted": "#9aa1ac",
    "border": "#2c3038",
    "input": "#262a31",
    "button": "#262a31",
    "button_text": "#f2f3f5",
    "pill_off_bg": "#2b2f37",
    "pill_off_fg": "#b6bcc6",
    "pill_on_bg": "#1d3a2a",
    "pill_on_fg": "#6fdc9b",
    "danger": "#ef6b60",
}


def palette(theme: str, accent: str, system_is_dark: bool = False) -> Dict[str, str]:
    """Return the colour table for a theme name ("light", "dark", "system")."""
    name = (theme or "system").lower()
    if name == "system":
        name = "dark" if system_is_dark else "light"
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
