import pytest

from cursoriskey.backend import FakeMouseBackend
from cursoriskey.engine import CursorEngine
from cursoriskey.movement import StepCalculator

from helpers import default_config


def make_engine(**overrides):
    config = default_config(**overrides)
    backend = FakeMouseBackend((100, 100))
    engine = CursorEngine(backend, StepCalculator(config), config.tick_hz)
    return engine, backend


def test_moves_the_cursor_while_a_direction_is_held():
    engine, backend = make_engine()
    engine.press("right", 0.0)
    moved = engine.tick(1.0 / 60)
    assert moved is True
    assert backend.position()[0] > 100
    assert backend.position()[1] == 100
    for step in range(1, 11):
        engine.tick(step * (1.0 / 60))
    # 240 px/s for ~0.18 s
    assert 130 <= backend.position()[0] <= 160


def test_slow_speeds_accumulate_instead_of_rounding_to_nothing():
    engine, backend = make_engine(fine_speed=30.0)
    engine.press("right", 0.0)
    engine.press("shift", 0.0)
    engine.tick(1.0 / 60)  # 0.5 px: nothing yet
    assert backend.position()[0] == 100
    engine.tick(2.0 / 60)  # 1.0 px total
    assert backend.position()[0] == 101


def test_release_stops_the_cursor():
    engine, backend = make_engine()
    engine.press("right", 0.0)
    engine.tick(1.0 / 60)
    engine.release("right")
    before = backend.position()
    assert engine.tick(2.0 / 60) is False
    assert backend.position() == before


def test_release_all_stops_everything():
    engine, backend = make_engine()
    engine.press("right", 0.0)
    engine.press("down", 0.0)
    engine.tick(1.0 / 60)
    engine.release_all()
    before = backend.position()
    assert engine.tick(2.0 / 60) is False
    assert backend.position() == before


def test_clicks_go_through_the_backend():
    engine, backend = make_engine()
    engine.click("left")
    engine.click("right")
    assert backend.clicks == ["left", "right"]


def test_a_long_gap_between_ticks_does_not_jump():
    engine, backend = make_engine()
    engine.press("right", 0.0)
    engine.tick(1.0 / 60)
    after_first = backend.position()[0]
    engine.tick(30.0)  # e.g. the laptop was asleep
    # the tick is capped at 0.25 s, so even at the accelerated speed the jump is small
    assert backend.position()[0] - after_first <= 250
