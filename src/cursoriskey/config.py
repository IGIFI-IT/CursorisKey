"""Configuration: defaults, validation, loading and saving.

The config file is plain JSON in the platform's usual per-user location so it
can be edited by hand without a settings UI:

    Windows  %APPDATA%\\CursorisKey\\config.json
    macOS    ~/Library/Application Support/CursorisKey/config.json
    Linux    $XDG_CONFIG_HOME/cursoriskey/config.json (~/.config by default)
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import dataclass, asdict, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple

from .keys import DIRECTIONS, as_combo_list, parse_combo

APP_DIR_NAME = "CursorisKey"
CONFIG_FILE_NAME = "config.json"

MIN_TICK_HZ = 10
MAX_TICK_HZ = 240

MIN_SPEED_LEVEL = 1
MAX_SPEED_LEVEL = 10
PIXELS_PER_LEVEL = 60
ACCENT_NAMES = ("blue", "green", "purple", "magenta")


def speed_for_level(level: int) -> float:
    level = max(MIN_SPEED_LEVEL, min(MAX_SPEED_LEVEL, int(level)))
    return float(level * PIXELS_PER_LEVEL)


def level_for_speed(speed: float) -> int:
    try:
        level = int(round(float(speed) / PIXELS_PER_LEVEL))
    except (TypeError, ValueError):
        level = 5
    return max(MIN_SPEED_LEVEL, min(MAX_SPEED_LEVEL, level))


def default_toggle_hotkey(platform: str | None = None) -> str:
    """The activation shortcut. The design uses a single key: F8."""
    return "f8"


def default_config_dict(platform: str | None = None) -> Dict[str, Any]:
    return {
        "toggle_hotkey": default_toggle_hotkey(platform),
        "speed_level": 5,
        "launch_at_login": False,
        "start_minimized": False,
        "theme": "system",
        "accent": "blue",
        "quit_hotkey": "<ctrl>+<alt>+q",
        "exit_key": "esc",
        "left_click": ["space", "enter"],
        "right_click": ["shift+space"],
        "speed": 300.0,
        "fine_speed": 60.0,
        "fast_speed": 900.0,
        "acceleration": True,
        "acceleration_delay": 0.35,
        "acceleration_max_multiplier": 4.0,
        "tick_hz": 60,
        "show_hud": True,
        "suppress_keys": True,
    }


@dataclass(frozen=True)
class Config:
    toggle_hotkey: str = "f8"
    speed_level: int = 5
    launch_at_login: bool = False
    start_minimized: bool = False
    theme: str = "system"
    accent: str = "blue"
    quit_hotkey: str = "<ctrl>+<alt>+q"
    exit_key: str = "esc"
    left_click: Tuple[str, ...] = ("space", "enter")
    right_click: Tuple[str, ...] = ("shift+space",)
    speed: float = 240.0
    fine_speed: float = 60.0
    fast_speed: float = 900.0
    acceleration: bool = True
    acceleration_delay: float = 0.35
    acceleration_max_multiplier: float = 4.0
    tick_hz: int = 60
    show_hud: bool = True
    suppress_keys: bool = True

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["left_click"] = list(self.left_click)
        data["right_click"] = list(self.right_click)
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], platform: str | None = None):
        """Build a config from a dict, falling back to defaults on bad values.

        Returns ``(config, warnings)``; warnings are human-readable strings
        naming the key that was rejected.
        """
        defaults = default_config_dict(platform)
        merged: Dict[str, Any] = dict(defaults)
        warnings: List[str] = []

        for key, value in dict(data or {}).items():
            if key in defaults:
                merged[key] = value
            else:
                warnings.append("unknown setting %r ignored" % (key,))

        # Combos: each must parse, and the main key must not be a modifier.
        for key in ("toggle_hotkey", "quit_hotkey"):
            try:
                combo = str(merged[key])
                parse_combo(combo)
                merged[key] = combo
            except (ValueError, TypeError) as exc:
                warnings.append("%s: %s (using default)" % (key, exc))
                merged[key] = defaults[key]

        for key in ("exit_key", "left_click", "right_click"):
            combos = as_combo_list(merged[key])
            valid: List[str] = []
            for combo in combos:
                try:
                    parse_combo(combo)
                    valid.append(combo)
                except (ValueError, TypeError) as exc:
                    warnings.append("%s: %s (dropped %r)" % (key, exc, combo))
            if not valid:
                warnings.append("%s: no valid keys left (using default)" % (key,))
                valid = as_combo_list(defaults[key])
            merged[key] = tuple(valid) if key != "exit_key" else valid[0]

        for key, minimum in (("speed", 1.0), ("fine_speed", 1.0), ("fast_speed", 1.0)):
            try:
                value = float(merged[key])
            except (TypeError, ValueError):
                warnings.append("%s: not a number (using default)" % (key,))
                value = float(defaults[key])
            if value < minimum:
                warnings.append("%s: must be at least %s (using default)" % (key, minimum))
                value = float(defaults[key])
            merged[key] = value

        try:
            tick_hz = int(merged["tick_hz"])
        except (TypeError, ValueError):
            warnings.append("tick_hz: not a whole number (using default)")
            tick_hz = int(defaults["tick_hz"])
        if not MIN_TICK_HZ <= tick_hz <= MAX_TICK_HZ:
            warnings.append(
                "tick_hz: must be between %d and %d (using default)" % (MIN_TICK_HZ, MAX_TICK_HZ)
            )
            tick_hz = int(defaults["tick_hz"])
        merged["tick_hz"] = tick_hz

        try:
            delay = float(merged["acceleration_delay"])
        except (TypeError, ValueError):
            warnings.append("acceleration_delay: not a number (using default)")
            delay = float(defaults["acceleration_delay"])
        merged["acceleration_delay"] = max(0.0, delay)

        try:
            multiplier = float(merged["acceleration_max_multiplier"])
        except (TypeError, ValueError):
            warnings.append("acceleration_max_multiplier: not a number (using default)")
            multiplier = float(defaults["acceleration_max_multiplier"])
        merged["acceleration_max_multiplier"] = max(1.0, multiplier)

        merged["acceleration"] = bool(merged["acceleration"])
        merged["show_hud"] = bool(merged["show_hud"])
        merged["suppress_keys"] = bool(merged["suppress_keys"])
        merged["launch_at_login"] = bool(merged["launch_at_login"])
        merged["start_minimized"] = bool(merged["start_minimized"])

        # The slider in the settings window is 1..10; the engine wants px/s.
        try:
            level = int(merged["speed_level"])
        except (TypeError, ValueError):
            level = int(defaults["speed_level"])
        level = max(MIN_SPEED_LEVEL, min(MAX_SPEED_LEVEL, level))
        given = data or {}
        if "speed_level" not in given and "speed" in given:
            level = level_for_speed(merged["speed"])
        merged["speed_level"] = level
        merged["speed"] = speed_for_level(level)

        theme = str(merged["theme"]).lower()
        from .theme import THEME_NAMES

        if theme not in THEME_NAMES:
            warnings.append("theme: must be one of %s (using system)" % ", ".join(THEME_NAMES))
            theme = "system"
        merged["theme"] = theme

        accent = str(merged["accent"]).lower()
        if accent not in ACCENT_NAMES:
            warnings.append("accent: must be one of %s (using blue)" % ", ".join(ACCENT_NAMES))
            accent = "blue"
        merged["accent"] = accent

        return cls(**merged), warnings


def config_dir(platform: str | None = None, env: Mapping[str, str] | None = None) -> Path:
    platform = sys.platform if platform is None else platform
    env = os.environ if env is None else env
    if platform.startswith("win"):
        base = env.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    elif platform == "darwin":
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = env.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / APP_DIR_NAME


def config_path(platform: str | None = None, env: Mapping[str, str] | None = None) -> Path:
    return config_dir(platform, env) / CONFIG_FILE_NAME


def load(path=None, platform: str | None = None):
    """Load the config file, creating it with defaults when it is missing."""
    target = Path(path) if path is not None else config_path(platform)
    warnings: List[str] = []
    if not target.exists():
        config, defaults_warnings = Config.from_dict({}, platform)
        try:
            save(config, target)
        except OSError as exc:  # read-only home, for example
            warnings.append("could not write %s: %s" % (target, exc))
        return config, warnings + defaults_warnings
    try:
        raw = json.loads(target.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        warnings.append("could not read %s: %s (using defaults)" % (target, exc))
        config, defaults_warnings = Config.from_dict({}, platform)
        return config, warnings + defaults_warnings
    if not isinstance(raw, dict):
        warnings.append("%s does not contain a JSON object (using defaults)" % (target,))
        raw = {}
    config, parse_warnings = Config.from_dict(raw, platform)
    return config, warnings + parse_warnings


def save(config: Config, path=None) -> Path:
    target = Path(path) if path is not None else config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    # Keep keys written by another version, and a copy of an unreadable file.
    extra = {}
    if target.exists():
        try:
            old = json.loads(target.read_text(encoding="utf-8-sig"))
            extra = {k: v for k, v in old.items() if k not in config.to_dict()}
        except (OSError, ValueError, AttributeError):
            target.with_suffix(".bak").write_bytes(target.read_bytes())
    payload = json.dumps({**extra, **config.to_dict()}, indent=2, sort_keys=True) + "\n"
    handle, temp_name = tempfile.mkstemp(dir=str(target.parent), prefix=".config-", suffix=".json")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(payload)
        os.replace(temp_name, target)
    except BaseException:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return target
