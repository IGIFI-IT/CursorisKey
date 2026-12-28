from cursoriskey.config import Config
from cursoriskey.movement import StepCalculator

from helpers import Clock, build_session, default_config


def test_arrows_do_nothing_until_the_mode_is_on():
    session, backend, clock = build_session()
    session.press("right")
    clock.advance(0.2)
    session.tick()
    assert backend.moves == []
    assert session.active is False


def test_the_hotkey_turns_the_mode_on_and_off():
    session, backend, clock = build_session()
    changes = []
    session.on_mode_change = changes.append

    session.press("ctrl")
    session.press("alt")
    session.press("space")
    assert session.active is True
    assert changes == [True]

    for key in ("space", "alt", "ctrl"):
        session.release(key)

    session.press("ctrl")
    session.press("alt")
    session.press("space")
    assert session.active is False
    assert changes == [True, False]


def test_holding_an_arrow_moves_the_cursor():
    session, backend, clock = build_session()
    session.press("ctrl")
    session.press("alt")
    session.press("space")
    for key in ("space", "alt", "ctrl"):
        session.release(key)

    session.press("right")
    for _ in range(12):
        clock.advance(1.0 / 60)
        session.tick()
    session.release("right")
    assert backend.position()[0] > 100
    assert backend.position()[1] == 100


def test_escape_leaves_the_mode_and_stops_the_cursor():
    session, backend, clock = build_session()
    session.press("ctrl")
    session.press("alt")
    session.press("space")
    for key in ("space", "alt", "ctrl"):
        session.release(key)

    session.press("right")
    clock.advance(1.0 / 60)
    session.tick()
    session.press("esc")
    assert session.active is False
    session.release("esc")
    before = backend.position()
    for _ in range(5):
        clock.advance(1.0 / 60)
        session.tick()
    assert backend.position() == before


def test_space_clicks_and_shift_space_right_clicks():
    session, backend, clock = build_session()
    session.set_active(True)

    session.press("space")
    session.release("space")
    assert backend.clicks == ["left"]

    session.press("shift")
    session.press("space")
    session.release("space")
    session.release("shift")
    assert backend.clicks == ["left", "right"]


def test_shift_is_the_fine_modifier_while_the_mode_is_on():
    config = default_config()
    session, backend, clock = build_session(config=config)
    session.set_active(True)

    session.press("shift")
    session.press("right")
    for _ in range(60):
        clock.advance(1.0 / 60)
        session.tick()
    # one second at the fine speed (60 px/s) instead of the base 240 px/s
    assert 55 <= backend.position()[0] - 100 <= 70


def test_the_quit_hotkey_asks_the_app_to_stop():
    quit_calls = []
    config = default_config()
    session, backend, clock = build_session(config=config)
    session.on_quit = lambda: quit_calls.append(True)

    session.press("ctrl")
    session.press("alt")
    session.press("q")
    assert session.quit_requested is True
    assert quit_calls == [True]


def test_key_repeat_does_not_re_trigger_the_hotkey():
    session, backend, clock = build_session()
    session.press("ctrl")
    session.press("alt")
    session.press("space")
    session.press("space")  # the OS repeating the key
    session.press("space")
    assert session.active is True


def test_applying_a_new_config_keeps_the_bindings_in_step():
    config = default_config()
    session, backend, clock = build_session(config=config)
    session.set_active(True)
    session.press("space")
    session.release("space")
    assert backend.clicks == ["left"]

    new_config, _ = Config.from_dict({"left_click": ["enter"], "speed": 480.0}, platform="linux")
    session.apply_config(new_config)

    session.press("space")
    session.release("space")
    assert backend.clicks == ["left"]

    session.press("enter")
    session.release("enter")
    assert backend.clicks == ["left", "left"]
    assert session.engine.calculator.config.speed == 480.0


def test_applying_a_new_config_rearms_the_hotkey():
    config = default_config()
    session, backend, clock = build_session(config=config)
    new_config, _ = Config.from_dict({"toggle_hotkey": "<ctrl>+<shift>+k"}, platform="linux")
    session.apply_config(new_config)

    session.press("ctrl")
    session.press("alt")
    session.press("space")
    assert session.active is False

    for key in ("space", "alt", "ctrl"):
        session.release(key)
    session.press("ctrl")
    session.press("shift")
    session.press("k")
    assert session.active is True
