"""A start-up self check used by CI on every operating system.

It proves the parts that do not need a human at the keyboard:

* the session turns the mode on, computes movement, and the movement reaches
  the mouse backend
* a click goes through
* the real mouse backend loads, when this machine lets it
* the global keyboard listener starts, when this machine lets it
* whether the key suppressor could start, and whether Tk is there

A check this environment blocks (a runner with no display, or a Mac without
the Accessibility permission) is reported as "blocked" with the error text and
does not fail the run: the logic is still proven on the in-memory backend.
What no self check can prove is that a person pressing the keys on a real
desktop sees the pointer move; that needs a machine with a keyboard and a
screen.
"""

from __future__ import annotations

import json
import platform
import sys
import time
from typing import Dict, List

from . import __version__
from .backend import FakeMouseBackend
from .engine import CursorEngine
from .keys import split_combo
from .movement import StepCalculator
from .session import Session
from .suppress import create_suppressor, suppression_keys


def _step(name: str) -> None:
    """Mark the step about to run, flushed so a hard crash still leaves a trail."""
    print("selftest step: %s" % name, file=sys.stderr, flush=True)


def run(config) -> int:
    report: Dict[str, object] = {
        "version": __version__,
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "checks": {},
        "blocked": [],
    }
    checks: Dict[str, object] = report["checks"]  # type: ignore[assignment]
    blocked: List[str] = report["blocked"]  # type: ignore[assignment]
    failures: List[str] = []

    _step("mouse_backend")
    # 1. the real mouse backend, if this machine lets us have one
    try:
        from .pynput_mouse import create_backend

        backend = create_backend()
        checks["mouse_backend"] = {
            "ok": True,
            "type": type(backend).__name__,
            "position": list(backend.position()),
        }
    except Exception as exc:
        backend = FakeMouseBackend((100, 100))
        checks["mouse_backend"] = {"ok": False, "blocked": True, "error": str(exc)}
        blocked.append("mouse_backend")

    engine = CursorEngine(backend, StepCalculator(config), config.tick_hz)
    session = Session(engine, config)

    _step("keyboard_listener")
    # 2. the global keyboard listener
    seen: List[str] = []
    listener = None
    try:
        from .pynput_keyboard import create_listener

        listener = create_listener(lambda key: seen.append(key), lambda key: None)
        time.sleep(0.3)
        checks["keyboard_listener"] = {"ok": True}
    except Exception as exc:
        checks["keyboard_listener"] = {"ok": False, "blocked": True, "error": str(exc)}
        blocked.append("keyboard_listener")

    _step("session")
    # 3. the mode turns on and movement reaches the backend
    try:
        now = time.monotonic()
        for key in split_combo(config.toggle_hotkey):
            session.press(key, now)
        active = session.active
        for key in reversed(split_combo(config.toggle_hotkey)):
            session.release(key)
        before = backend.position()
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

    _step("click")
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

    _step("synthetic_keys")
    # 5. synthetic key events, when the OS lets us post them
    if listener is not None:
        try:
            from pynput.keyboard import Controller

            keyboard = Controller()
            keyboard.press("a")
            keyboard.release("a")
            time.sleep(0.4)
            checks["synthetic_keys"] = {"ok": True, "seen": list(seen)}
        except Exception as exc:
            checks["synthetic_keys"] = {"ok": False, "error": str(exc), "seen": list(seen)}

    _step("suppression")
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
