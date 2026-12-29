"""Changing a setting must not change the mode the user is in."""

from __future__ import annotations

from cursoriskey.config import Config
from cursoriskey.session import Session


class FakeEngine:
    """Stands in for the cursor engine: the session only sets its calculator."""

    def __init__(self):
        self.calculator = None
        self.steps = []

    def step(self, direction, count=1):
        self.steps.append((direction, count))

    def release_all(self):
        self.steps.clear()


def make_session(**overrides):
    config, _ = Config.from_dict({**overrides}, platform="linux")
    return Session(FakeEngine(), config)


def test_changing_the_speed_keeps_the_mode_on():
    session = make_session()
    session.set_active(True)
    faster, _ = Config.from_dict({"speed_level": 9}, platform="linux")
    session.apply_config(faster)
    assert session.active is True, "dragging the speed slider switched the mode off"


def test_changing_the_speed_while_off_stays_off():
    session = make_session()
    assert session.active is False
    faster, _ = Config.from_dict({"speed_level": 9}, platform="linux")
    session.apply_config(faster)
    assert session.active is False


def test_a_new_speed_reaches_the_engine():
    session = make_session(speed_level=3)
    faster, _ = Config.from_dict({"speed_level": 10}, platform="linux")
    session.apply_config(faster)
    slow = session.engine.calculator
    session.apply_config(make_session(speed_level=3).config)
    fast = session.engine.calculator
    assert fast is not slow


def test_the_keys_held_while_the_speed_changes_keep_moving_the_pointer():
    """The client's report: dragging the slider stopped the arrow keys.

    The real engine forgets which keys are down when the mode is switched off
    and on again, and no new key press arrives while the arrow is still held,
    so the pointer sat still. A speed change has to leave both alone.
    """
    from tests.helpers import Clock, build_session

    clock = Clock()
    session, backend, clock = build_session(clock=clock)
    session.set_active(True)
    session.press("right", now=clock.now)

    faster, _ = Config.from_dict({"speed_level": 10}, platform="linux")
    session.apply_config(faster)

    assert session.active is True
    assert "right" in session.engine.keys, "the held arrow key was dropped"

    before = backend.position()
    clock.advance(0.1)
    session.tick(now=clock.now)
    assert backend.position() != before, "the pointer did not move after the speed change"
