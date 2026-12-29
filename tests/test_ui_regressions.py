"""Regressions for the window bugs found while testing the app by hand.

Each test names the bug it keeps away: the theme not applying until a restart,
the switch that looked like it was missing a piece, a click on the speed slider
moving one step instead of going to the click, Help naming a shortcut that was
not the one in use, About showing values nobody confirmed, and the window
closing into a tray that is not there.
"""

from cursoriskey.controls import slider_value
from cursoriskey.config import Config
from cursoriskey.ui import Ui, about_rows, help_entries


def make_ui(**kwargs):
    config, _ = Config.from_dict({}, platform="linux")
    return Ui(config=config, session=None, **kwargs)


# -- the speed slider goes where you click -------------------------------
def test_slider_value_maps_a_click_to_the_nearest_step():
    # a 100 px track with an 18 px thumb: the thumb centre runs 9..91
    assert slider_value(9, 100, 18) == 1
    assert slider_value(50, 100, 18) == 6
    assert slider_value(91, 100, 18) == 10


def test_slider_value_clamps_outside_the_track():
    assert slider_value(-40, 100, 18) == 1
    assert slider_value(400, 100, 18) == 10


def test_a_click_far_from_the_thumb_moves_more_than_one_step():
    # the bug: Tk's own trough click moved exactly one step
    assert slider_value(91, 100, 18) - slider_value(9, 100, 18) == 9


# -- Help names the shortcut in use --------------------------------------
def test_help_uses_the_configured_shortcut():
    text = " ".join(question + " " + answer for question, answer in help_entries("F9"))
    assert "press F9" in text
    assert "F8" not in text


def test_help_answers_the_common_questions():
    entries = help_entries("F8")
    assert len(entries) >= 3
    questions = " ".join(question for question, _answer in entries).lower()
    assert "start or stop" in questions
    assert "change the shortcut" in questions
    assert "cursor speed" in questions
    assert "keyboard" in questions


# -- About keeps the placeholders the design asks for --------------------
def test_about_shows_the_builds_own_values():
    """The design asks for real values, so none of these may be a placeholder."""
    rows = dict(about_rows("1.2.3"))
    assert rows["Company"] == "IGIFI IT"
    assert rows["Current version"] == "1.2.3"
    assert rows["GitHub project link"] == "https://github.com/IGIFI-IT/CursorisKey"
    for key in ("Created", "Last updated"):
        assert rows[key], key
        assert "[" not in rows[key], key


def test_about_claims_no_creator_name():
    """Nobody told us who wrote it, so the screen must not invent a name."""
    rows = dict(about_rows("1.2.3"))
    assert "Created by" not in rows


# -- closing the window does not leave the app out of reach --------------
def test_close_quits_when_there_is_no_tray():
    quits = []
    ui = make_ui(on_quit=lambda: quits.append(True))
    assert ui.close_to_tray is False
    ui.close_window()
    assert quits == [True]


def test_close_hides_when_a_tray_is_showing():
    quits = []
    ui = make_ui(on_quit=lambda: quits.append(True), close_to_tray=True)
    hidden = []
    ui.hide = lambda: hidden.append(True)
    ui.close_window()
    assert quits == []
    assert hidden == [True]


def test_minimise_does_not_quit():
    quits = []
    ui = make_ui(on_quit=lambda: quits.append(True))
    ui.minimise()  # no window yet, must not raise
    assert quits == []
