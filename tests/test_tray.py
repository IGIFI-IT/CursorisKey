"""The tray icon must not claim to be on screen when it is not.

pystray's X11 backend sets ``visible`` as soon as its loop is running, even
when it never found a tray to dock into. Trusting that flag would let the
window close to an icon that nobody can click.
"""

from cursoriskey.tray import TrayIcon


class _Icon:
    def __init__(self, visible, manager="unset"):
        self.visible = visible
        if manager != "unset":
            self._systray_manager = manager


def _tray(icon):
    tray = TrayIcon(lambda: None, lambda: None, lambda: None)
    tray._icon = icon
    tray.available = True
    return tray


def test_an_icon_with_no_tray_behind_it_is_not_visible():
    assert _tray(_Icon(True, None)).is_visible() is False


def test_an_icon_docked_in_a_tray_is_visible():
    assert _tray(_Icon(True, object())).is_visible() is True


def test_other_backends_are_taken_at_their_word():
    assert _tray(_Icon(True)).is_visible() is True
    assert _tray(_Icon(False)).is_visible() is False


def test_a_failed_dock_keeps_the_window_on_screen():
    tray = _tray(_Icon(True, None))
    assert tray.wait_visible(0.2) is False
    assert tray.available is False
