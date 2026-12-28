import sys

from cursoriskey import autostart


def test_the_launch_command_points_at_this_python():
    command = autostart.launch_command()
    assert command[0] == sys.executable


def test_linux_start_at_login_writes_and_removes_a_desktop_file(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    ok, message = autostart.set_enabled(True, platform="linux")
    assert ok
    path = tmp_path / "autostart" / "cursoriskey.desktop"
    assert path.exists()
    body = path.read_text()
    assert "[Desktop Entry]" in body
    assert "Exec=" in body
    assert autostart.is_enabled(platform="linux") is True

    ok, message = autostart.set_enabled(False, platform="linux")
    assert ok
    assert not path.exists()
    assert autostart.is_enabled(platform="linux") is False
