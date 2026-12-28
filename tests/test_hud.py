"""The indicator must never be the reason the app fails to start."""

import sys

from cursoriskey.hud import Hud


def test_disabled_hud_does_nothing():
    hud = Hud(enabled=False)
    assert hud.start() is False
    hud.set_active(True)  # must not raise
    hud.stop()


def test_hud_survives_a_missing_tk(monkeypatch):
    monkeypatch.setitem(sys.modules, "tkinter", None)  # import tkinter now fails
    hud = Hud(enabled=True)
    assert hud.start() is False
    assert hud.available is False
    hud.set_active(True)
    hud.stop()
