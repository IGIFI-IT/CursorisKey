"""Start at sign-in: one small file per platform, nothing global.

Windows  HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run
macOS    ~/Library/LaunchAgents/com.igifi.cursoriskey.plist
Linux    ~/.config/autostart/cursoriskey.desktop
"""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

LOGGER = logging.getLogger(__name__)

APP_NAME = "CursorisKey"
BUNDLE_ID = "com.igifi.cursoriskey"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def launch_command(extra=()) -> list:
    """How to start this copy of the app again."""
    if getattr(sys, "frozen", False):
        command = [sys.executable]
    else:
        command = [sys.executable, "-m", "cursoriskey"]
    return command + [arg for arg in extra if arg]


def _linux_desktop_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "autostart" / "cursoriskey.desktop"


def _macos_plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / ("%s.plist" % BUNDLE_ID)


def is_enabled(platform: str | None = None) -> bool:
    platform = sys.platform if platform is None else platform
    try:
        if platform.startswith("win"):
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
                winreg.QueryValueEx(key, APP_NAME)
            return True
        if platform == "darwin":
            return _macos_plist_path().exists()
        return _linux_desktop_path().exists()
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_enabled(enabled: bool, platform: str | None = None, extra=()) -> tuple:
    """Turn start-at-sign-in on or off. Returns (ok, message)."""
    platform = sys.platform if platform is None else platform
    command = launch_command(extra)
    try:
        if platform.startswith("win"):
            return _set_windows(enabled, command)
        if platform == "darwin":
            return _set_macos(enabled, command)
        return _set_linux(enabled, command)
    except OSError as exc:
        LOGGER.warning("could not change start at sign-in: %s", exc)
        return False, str(exc)


def _set_windows(enabled: bool, command: list) -> tuple:
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, subprocess.list2cmdline(command))
            return True, "CursorisKey will start when you sign in"
        try:
            winreg.DeleteValue(key, APP_NAME)
        except FileNotFoundError:
            pass
        return True, "CursorisKey will not start when you sign in"


def _set_macos(enabled: bool, command: list) -> tuple:
    path = _macos_plist_path()
    if not enabled:
        if path.exists():
            path.unlink()
        return True, "CursorisKey will not start when you sign in"
    path.parent.mkdir(parents=True, exist_ok=True)
    arguments = "".join("        <string>%s</string>\n" % part for part in command)
    path.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
        '<plist version="1.0">\n<dict>\n'
        '    <key>Label</key>\n    <string>%s</string>\n'
        '    <key>ProgramArguments</key>\n    <array>\n%s    </array>\n'
        '    <key>RunAtLoad</key>\n    <true/>\n</dict>\n</plist>\n' % (BUNDLE_ID, arguments),
        encoding="utf-8",
    )
    return True, "CursorisKey will start when you sign in"


def _set_linux(enabled: bool, command: list) -> tuple:
    path = _linux_desktop_path()
    if not enabled:
        if path.exists():
            path.unlink()
        return True, "CursorisKey will not start when you sign in"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "[Desktop Entry]\nType=Application\nName=%s\n"
        "Comment=Control the mouse cursor with the keyboard\n"
        "Exec=%s\nX-GNOME-Autostart-enabled=true\nTerminal=false\n" % (APP_NAME, " ".join(command)),
        encoding="utf-8",
    )
    return True, "CursorisKey will start when you sign in"
