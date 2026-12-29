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

        self._thread = threading.Thread(target=self._run, name="cursoriskey-tray", daemon=True)
        self._thread.start()
        self.available = True
        # pystray only docks the icon once its own loop is running, a moment
        # after the thread starts. Waiting here is what tells the difference
        # between "the tray has the icon" and "the tray quietly failed", and
        # closing the window must not depend on winning that race.
        for _ in range(30):
            if self.is_visible():
                return True
            time.sleep(0.1)
        LOGGER.info("the tray icon did not appear; the window is the only way in")
        self.available = False
        return False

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
            return bool(icon.visible)
        except Exception:  # pragma: no cover - tray backend quirk
            return False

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
