"""The windows must never be the reason the app fails to start."""

import sys

from cursoriskey.ui import Ui


def test_ui_reports_unavailable_without_tk(monkeypatch):
    monkeypatch.setitem(sys.modules, "tkinter", None)  # import tkinter now fails
    ui = Ui(config=None, session=None)
    assert ui.start() is False
    assert ui.available is False
    ui.set_active(True)  # must not raise
    ui.stop()
