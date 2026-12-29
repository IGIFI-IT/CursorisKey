"""Every theme paints the window; the text stays readable on it."""

from __future__ import annotations

import pytest

from cursoriskey.config import Config
from cursoriskey.theme import THEMES, palette


def luminance(colour: str) -> float:
    red, green, blue = (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


@pytest.mark.parametrize("name", [entry[0] for entry in THEMES])
def test_a_theme_colours_the_window(name):
    colours = palette(name, "blue", False)
    plain = palette("light", "blue", False)
    assert colours["window"] != plain["window"] or name == "light"
    assert colours["window"].startswith("#") and len(colours["window"]) == 7


@pytest.mark.parametrize("name", [entry[0] for entry in THEMES])
def test_the_text_is_readable_on_every_theme(name):
    colours = palette(name, "blue", False)
    difference = abs(luminance(colours["text"]) - luminance(colours["window"]))
    assert difference > 0.5, "text and window are too close to read on %s" % name


@pytest.mark.parametrize("name", ["red", "blue", "yellow", "green", "purple"])
def test_a_coloured_theme_keeps_the_card_lighter_than_the_window(name):
    colours = palette(name, "blue", False)
    assert luminance(colours["card_tint"]) > luminance(colours["window"])


def test_the_config_accepts_every_theme_the_cards_offer():
    for name, _label, _card, _dot in THEMES:
        config, warnings = Config.from_dict({"theme": name}, platform="linux")
        assert config.theme == name
        assert not [w for w in warnings if w.startswith("theme")]


def test_an_unknown_theme_falls_back_to_system():
    config, warnings = Config.from_dict({"theme": "chartreuse"}, platform="linux")
    assert config.theme == "system"
    assert warnings
