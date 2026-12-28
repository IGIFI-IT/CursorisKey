from cursoriskey.suppress import Suppressor, create_suppressor, suppression_keys

from helpers import default_config


def test_suppression_keys_cover_the_mode_keys():
    keys = suppression_keys(default_config())
    assert {"up", "down", "left", "right", "space", "enter", "esc"} <= keys
    assert not ({"shift", "ctrl", "alt", "cmd"} & keys)


def test_the_plain_suppressor_does_nothing():
    suppressor = Suppressor()
    assert suppressor.available is False
    assert suppressor.start({"right"}) is False
    suppressor.set_active(True)
    suppressor.set_active(False)
    suppressor.stop()


def test_the_right_suppressor_is_picked_per_platform():
    assert create_suppressor("win32").name == "windows-hook"
    assert create_suppressor("darwin").name == "macos-eventtap"
    assert create_suppressor("linux").name == "x11-grab"
    assert create_suppressor("freebsd12").name == "none"


def test_config_has_suppression_on_by_default():
    config = default_config()
    assert config.suppress_keys is True
    off, warnings = type(config).from_dict({"suppress_keys": False}, platform="linux")
    assert off.suppress_keys is False
    assert warnings == []
