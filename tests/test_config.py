import json

from cursoriskey.config import (
    Config,
    config_dir,
    config_path,
    default_config_dict,
    default_toggle_hotkey,
    load,
    save,
)


def test_the_macos_default_uses_cmd_not_ctrl():
    config, _ = Config.from_dict({}, platform="darwin")
    assert config.toggle_hotkey == "<cmd>+<alt>+space"


def test_default_hotkey_depends_on_the_platform():
    assert default_toggle_hotkey("darwin") == "<cmd>+<alt>+space"
    assert default_toggle_hotkey("win32") == "<ctrl>+<alt>+space"
    assert default_toggle_hotkey("linux") == "<ctrl>+<alt>+space"


def test_config_dir_per_platform(tmp_path):
    env = {"APPDATA": str(tmp_path / "roaming"), "XDG_CONFIG_HOME": str(tmp_path / "xdg")}
    assert config_dir("win32", env) == tmp_path / "roaming" / "CursorisKey"
    assert config_dir("linux", env) == tmp_path / "xdg" / "CursorisKey"
    assert config_path("linux", env).name == "config.json"


def test_defaults_round_trip_through_a_dict():
    data = default_config_dict("linux")
    config, warnings = Config.from_dict(data, platform="linux")
    assert warnings == []
    assert config.to_dict() == data


def test_bad_values_fall_back_and_warn():
    config, warnings = Config.from_dict(
        {"speed": "fast", "tick_hz": 5000, "toggle_hotkey": "", "nonsense": 1}, platform="linux"
    )
    assert config.speed == 240.0
    assert config.tick_hz == 60
    assert config.toggle_hotkey == "<ctrl>+<alt>+space"
    joined = " ".join(warnings)
    assert "speed" in joined
    assert "tick_hz" in joined
    assert "toggle_hotkey" in joined
    assert "nonsense" in joined


def test_click_bindings_accept_a_list_or_a_string():
    config, _ = Config.from_dict({"left_click": "space", "right_click": ["shift+space"]}, platform="linux")
    assert config.left_click == ("space",)
    assert config.right_click == ("shift+space",)


def test_save_then_load_returns_the_same_settings(tmp_path):
    path = tmp_path / "config.json"
    config, _ = Config.from_dict({"speed": 300, "show_hud": False}, platform="linux")
    save(config, path)
    loaded, warnings = load(path, platform="linux")
    assert warnings == []
    assert loaded.speed == 300.0
    assert loaded.show_hud is False
    assert json.loads(path.read_text())["speed"] == 300


def test_load_creates_the_file_when_it_is_missing(tmp_path):
    path = tmp_path / "nested" / "config.json"
    config, warnings = load(path, platform="linux")
    assert warnings == []
    assert path.exists()
    assert config.toggle_hotkey in ("<ctrl>+<alt>+space", "<cmd>+<alt>+space")


def test_load_survives_a_broken_file(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    config, warnings = load(path, platform="linux")
    assert config.speed == 240.0
    assert warnings and "could not read" in warnings[0]
