"""The tray icon: settings, on/off and quit, without a window in the way."""

from __future__ import annotations

import logging
import threading
import time
from typing import Callable, Optional

LOGGER = logging.getLogger(__name__)


def make_icon_image(size: int = 64):
    """A simple arrow cursor drawn with Pillow."""
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    scale = size / 64.0
    arrow = [(16, 6), (16, 50), (27, 39), (35, 57), (44, 52), (36, 35), (50, 35)]
    points = [(x * scale, y * scale) for x, y in arrow]
    draw.polygon(points, fill=(30, 30, 30, 255), outline=(255, 255, 255, 255))
    return image


class TrayIcon:
    def __init__(
        self,
        on_settings: Callable[[], None],
        on_toggle: Callable[[], None],
        on_quit: Callable[[], None],
        on_show: Optional[Callable[[], None]] = None,
    ):
        self.on_settings = on_settings
        self.on_toggle = on_toggle
        self.on_quit = on_quit
        self.on_show = on_show
        self._icon = None
        self._thread = None
        self.available = False
        self.started_at = None

    def start(self) -> bool:
        try:
            import pystray
        except Exception as exc:
            LOGGER.info("no tray icon (%s)", exc)
            return False
        try:
            image = make_icon_image()
        except Exception as exc:  # pragma: no cover - Pillow missing
            LOGGER.info("no tray icon: could not draw one (%s)", exc)
            return False

        items = [
            pystray.MenuItem("Settings…", lambda *_: self.on_settings()),
            pystray.MenuItem("Turn cursor mode on / off", lambda *_: self.on_toggle()),
        ]
        if self.on_show is not None:
            # A double click runs the default item, and the default must be the
            # one that brings the window back, not Settings.
            items.insert(0, pystray.MenuItem("Show window", lambda *_: self.on_show(), default=True))
        items.extend([pystray.Menu.SEPARATOR, pystray.MenuItem("Quit", lambda *_: self.on_quit())])

        try:
            self._icon = pystray.Icon("CursorisKey", image, "CursorisKey", pystray.Menu(*items))
        except Exception as exc:  # pragma: no cover - depends on the machine
            LOGGER.info("no tray icon (%s)", exc)
            return False

        self.started_at = time.monotonic()
        self._thread = threading.Thread(target=self._run, name="cursoriskey-tray", daemon=True)
        self._thread.start()
        self.available = True
        return True

    def wait_visible(self, timeout: float = 2.0) -> bool:
        """Wait for the icon to reach the desktop, then say whether it did.

        pystray only docks the icon once its own loop is running, which happens
        a moment after the thread starts. This is called by whoever needs the
        answer; start() itself returns at once so the window is not held up.
        """
        deadline = time.monotonic() + max(0.0, float(timeout))
        while time.monotonic() < deadline:
            if self.is_visible():
                if self.started_at is not None:
                    LOGGER.info("the tray icon is on screen %.2f s after the app asked for it",
                                time.monotonic() - self.started_at)
                return True
            time.sleep(0.05)
        if not self.is_visible():
            LOGGER.info("the tray icon did not appear; the window is the only way in")
            self.available = False
            return False
        return True

    def _run(self) -> None:
        try:
            self._icon.run()
        except Exception as exc:  # pragma: no cover - depends on the machine
            LOGGER.info("the tray icon stopped (%s)", exc)
            self.available = False

    def is_visible(self) -> bool:
        """True only when the desktop actually shows the icon.

        pystray can start happily and then fail to dock the icon (a desktop
        with no system tray, or a bare X server). When that happens the window
        is the only way in, so it must not close to a tray that is not there.
        """
        icon = self._icon
        if icon is None or not self.available:
            return False
        try:
            if not icon.visible:
                return False
        except Exception:  # pragma: no cover - tray backend quirk
            return False
        # On X11 pystray says the icon is visible even when it never found a
        # tray to dock into, so ask that backend whether it really has one.
        # Other backends do not carry this attribute and are taken at their word.
        if hasattr(icon, "_systray_manager"):
            return getattr(icon, "_systray_manager", None) is not None
        return True

    def set_active(self, active: bool) -> None:
        if self._icon is None:
            return
        try:
            self._icon.title = "CursorisKey - cursor mode on" if active else "CursorisKey"
        except Exception:  # pragma: no cover - tray backend quirk
            pass

    def stop(self) -> None:
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
        self.available = False
