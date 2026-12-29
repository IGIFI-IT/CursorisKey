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
