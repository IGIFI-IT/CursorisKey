import math

import pytest

from cursoriskey.movement import DIAGONAL_SCALE, StepCalculator, direction_vector

from helpers import default_config


def test_direction_vector():
    assert direction_vector({"right"}) == (1, 0)
    assert direction_vector({"left", "up"}) == (-1, -1)
    assert direction_vector({"up", "down"}) == (0, 0)
    assert direction_vector(set()) == (0, 0)


def test_speeds_follow_the_modifiers():
    calculator = StepCalculator(default_config())
    assert calculator.speed({"right"})[0] == pytest.approx(300.0)
    assert calculator.speed({"right", "shift"})[0] == pytest.approx(60.0)
    assert calculator.speed({"right", "ctrl"})[0] == pytest.approx(900.0)


def test_diagonal_is_not_faster():
    calculator = StepCalculator(default_config())
    speed, dx, dy = calculator.speed({"right", "down"})
    assert (dx, dy) == (1, 1)
    assert speed == pytest.approx(300.0 * DIAGONAL_SCALE)
    total = math.hypot(speed, speed)
    assert total == pytest.approx(300.0)


def test_acceleration_ramps_after_the_delay_and_is_capped():
    calculator = StepCalculator(default_config())
    assert calculator.speed({"right"}, held_seconds=0.0)[0] == pytest.approx(300.0)
    assert calculator.speed({"right"}, held_seconds=0.35)[0] == pytest.approx(300.0)
    # ramp = (4 - 1) / 1.5 = 2 per second after the delay
    assert calculator.speed({"right"}, held_seconds=0.85)[0] == pytest.approx(600.0)
    assert calculator.speed({"right"}, held_seconds=10.0)[0] == pytest.approx(1200.0)


def test_acceleration_is_off_with_a_modifier_or_in_the_config():
    calculator = StepCalculator(default_config())
    assert calculator.speed({"right", "shift"}, held_seconds=5.0)[0] == pytest.approx(60.0)
    assert calculator.speed({"right", "ctrl"}, held_seconds=5.0)[0] == pytest.approx(900.0)

    plain = StepCalculator(default_config(acceleration=False))
    assert plain.speed({"right"}, held_seconds=5.0)[0] == pytest.approx(300.0)


def test_no_direction_means_no_speed():
    calculator = StepCalculator(default_config())
    assert calculator.speed({"ctrl"}, held_seconds=2.0) == (0.0, 0, 0)
