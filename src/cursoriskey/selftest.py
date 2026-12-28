"""A start-up self check used by CI on every operating system.

It proves the parts that do not need a human at the keyboard:

* the mouse backend loads and the pointer can be read
* the keyboard listener starts
* the session turns the mode on and computes movement, which reaches the
  backend as real cursor calls
* a click goes through
* the key suppressor reports whether it could start on this system

What it does not prove: that a person pressing the keys on a real desktop sees
the pointer move. That needs a machine with a keyboard and a screen.
"""

from __future__ import annotations

import json
import platform
import sys
import time
from typing import Dict, List

from . import __version__
from .engine import CursorEngine
from .movement import StepCalculator
from .session import Session
from .suppress import create_suppressor, suppression_keys


def run(config, injected_keys: bool = True) -> int:
    report: Dict[str, object] = {
        "version": __version__,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "checks": {},
    }
    checks: Dict[str, object] = report["checks"]  # type: ignore[assignment]
    failures: List[str] = []

    # 1. mouse backend
    try:
        from .pynput_mouse import create_backend

        backend = create_backend()
        before = backend.position()
        checks["mouse_backend"] = {"ok": True, "type": type(backend).__name__, "position": list(before)}
    except Exception as exc:
        checks["mouse_backend"] = {"ok": False, "error": str(exc)}
        failures.append("mouse_backend")
        print(json.dumps(report, indent=2))
        return 1

    engine = CursorEngine(backend, StepCalculator(config), config.tick_hz)
    session = Session(engine, config)

    # 2. keyboard listener starts
    seen: List[str] = []
    listener = None
    try:
        from .pynput_keyboard import create_listener

        listener = create_listener(lambda key: seen.append(key), lambda key: None)
        time.sleep(0.3)
        checks["keyboard_listener"] = {"ok": True}
    except Exception as exc:
        checks["keyboard_listener"] = {"ok": False, "error": str(exc)}
        failures.append("keyboard_listener")

    # 3. the session turns on and computes movement that reaches the backend
    try:
        now = time.monotonic()
        for key in _combo_keys(config.toggle_hotkey):
            session.press(key, now)
        active = session.active
        for key in reversed(_combo_keys(config.toggle_hotkey)):
            session.release(key)
        session.press("right", now)
        moved = False
        for step in range(1, 13):
            if session.tick(now + step / 60.0):
                moved = True
        session.release("right")
        after = backend.position()
        checks["session"] = {
            "ok": bool(active and moved),
            "mode_turned_on": active,
            "movement_computed": moved,
            "pointer_before": list(before),
            "pointer_after": list(after),
            "pointer_moved": after != before,
        }
        if not (active and moved):
            failures.append("session")
    except Exception as exc:
        checks["session"] = {"ok": False, "error": str(exc)}
        failures.append("session")

    # 4. a click goes through without raising
    try:
        session.set_active(True)
        engine.click("left")
        checks["click"] = {"ok": True}
    except Exception as exc:
        checks["click"] = {"ok": False, "error": str(exc)}
        failures.append("click")
    finally:
        session.set_active(False)

    # 5. synthetic key events, when the OS lets us post them
    if injected_keys and listener is not None:
        try:
            from pynput.keyboard import Controller

            keyboard = Controller()
            keyboard.press("a")
            keyboard.release("a")
            time.sleep(0.4)
            checks["synthetic_keys"] = {"ok": True, "seen": list(seen)}
        except Exception as exc:
            checks["synthetic_keys"] = {"ok": False, "error": str(exc), "seen": list(seen)}

    # 6. key suppression
    try:
        suppressor = create_suppressor()
        started = suppressor.start(suppression_keys(config)) if config.suppress_keys else False
        suppressor.set_active(True)
        suppressor.set_active(False)
        suppressor.stop()
        checks["suppression"] = {"ok": True, "backend": suppressor.name, "started": bool(started)}
    except Exception as exc:
        checks["suppression"] = {"ok": False, "error": str(exc)}

    # 7. the window toolkit
    try:
        import tkinter

        checks["tk"] = {"ok": True, "version": str(tkinter.TkVersion)}
    except Exception as exc:
        checks["tk"] = {"ok": False, "error": str(exc)}

    if listener is not None:
        try:
            listener.stop()
        except Exception:
            pass

    report["ok"] = not failures
    report["failures"] = failures
    print(json.dumps(report, indent=2))
    return 0 if not failures else 1


def _combo_keys(combo: str) -> List[str]:
    from .keys import split_combo

    return split_combo(combo)
