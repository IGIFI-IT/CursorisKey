"""Wiring: config, backends, the tick loop, the windows, the tray and suppression."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
import time

from . import __version__, single
from .config import Config, config_path, load
from .engine import CursorEngine
from .movement import StepCalculator
from .pynput_keyboard import create_listener
from .pynput_mouse import create_backend
from .session import Session
from .suppress import Suppressor, create_suppressor, has_x11_display, is_wayland, suppression_keys
from .tray import TrayIcon
from .ui import Ui

LOGGER = logging.getLogger("cursoriskey")

WAYLAND_HELP = """\
CursorisKey cannot move the pointer on Wayland: Wayland does not let an
application move the pointer. Two ways forward:

  1. Log in to an X11 session and start the app again.
  2. Keep the Wayland session and let the app talk to XWayland. XWayland gives
     X11 apps a display, so start the app with DISPLAY set (it usually already
     is) and pointer control works for the X11 windows it can reach. Some
     desktops limit this; if the pointer does not move, use option 1.
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cursoriskey",
        description="Control the mouse cursor with the keyboard.",
    )
    parser.add_argument("--config", metavar="PATH", help="use this config file instead of the default one")
    parser.add_argument("--no-hud", action="store_true", help="do not show the on-screen indicator")
    parser.add_argument("--no-tray", action="store_true", help="do not add a tray icon")
    parser.add_argument("--no-window", action="store_true", help="run without the control window")
    parser.add_argument("--selftest", action="store_true", help="run the self check, print JSON and exit")
    parser.add_argument(
        "--open-settings",
        action="store_true",
        help="open the settings window at start-up (handy for testing)",
    )
    parser.add_argument("--print-config", action="store_true", help="print the config path and settings, then exit")
    parser.add_argument("--verbose", action="store_true", help="log more detail")
    parser.add_argument("--version", action="version", version="CursorisKey %s" % __version__)
    return parser


def tick_loop(session: Session, tick_hz: int, stop: threading.Event) -> None:
    interval = 1.0 / max(1, int(tick_hz))
    next_at = time.monotonic()
    while not stop.is_set():
        try:
            session.tick()
        except Exception:  # a single bad tick must not kill the app
            LOGGER.exception("moving the cursor failed")
        next_at += interval
        delay = next_at - time.monotonic()
        if delay > 0:
            stop.wait(delay)
        else:
            next_at = time.monotonic()


class Application:
    def __init__(self, config: Config, args):
        self.config = config
        self.args = args
        self.stop_event = threading.Event()
        self.backend = None
        self.engine = None
        self.session = None
        self.ui = None
        self.tray = None
        self.suppressor = None
        self.listener = None
        self.ticker = None

    # -- mode changes reach the window, the tray and the key grabber -------
    def _on_mode_change(self, active: bool) -> None:
        LOGGER.info("cursor mode %s", "on" if active else "off")
        if self.ui is not None:
            self.ui.set_active(active)
        if self.tray is not None:
            self.tray.set_active(active)
        if self.suppressor is not None:
            self.suppressor.set_active(active)

    def _start_suppression(self) -> None:
        self.suppressor = create_suppressor() if self.config.suppress_keys else Suppressor()
        if not self.config.suppress_keys:
            LOGGER.info("key suppression is off in the config")
            return
        started = self.suppressor.start(suppression_keys(self.config))
        if started:
            LOGGER.info("keys are swallowed while the mode is on (%s)", self.suppressor.name)
        else:
            LOGGER.warning(
                "keys are not swallowed on this system (%s); the arrow keys will "
                "also reach the app in focus. Set \"suppress_keys\": false to hide this.",
                self.suppressor.name,
            )

    def apply_config(self, config: Config) -> None:
        before = suppression_keys(self.config)
        self.config = config
        self.session.apply_config(config)
        self.engine.calculator = StepCalculator(config)
        self.engine.tick_hz = config.tick_hz
        # Restarting the keyboard hook throws away the keys it is holding, so
        # it only happens when the keys it swallows really changed. A speed
        # change must not stop the arrow keys the user is pressing.
        if self.suppressor is not None and suppression_keys(config) != before:
            was_active = self.session.active
            self.suppressor.stop()
            self._start_suppression()
            self.suppressor.set_active(was_active)

    def run(self) -> int:
        wake = single.claim()
        if wake is None:
            LOGGER.info("already running; asked it to show its window")
            return 0

        try:
            self.backend = create_backend()
        except Exception as exc:
            LOGGER.error("could not reach the mouse: %s", exc)
            return 2

        self.engine = CursorEngine(self.backend, StepCalculator(self.config), self.config.tick_hz)
        self.session = Session(
            self.engine,
            self.config,
            on_mode_change=self._on_mode_change,
            on_quit=self.stop_event.set,
        )

        ui_config = self.config
        if self.args.no_hud:
            ui_config, _ = Config.from_dict({**self.config.to_dict(), "show_hud": False})
        self.ui = Ui(
            ui_config,
            self.session,
            on_apply=self.apply_config,
            on_quit=self.stop_event.set,
            path=self.args.config or config_path(),
            version=__version__,
        )
        # The tray icon is started before the window is built, so it is already
        # docked when the window appears. Building the window first is what made
        # the icon show up late. Its menu actions look the window up when they
        # run, so they are safe before the window exists.
        if not self.args.no_tray:
            self.tray = TrayIcon(
                on_settings=lambda: self.ui.open_settings(),
                on_toggle=lambda: self.ui.toggle_mode(),
                on_quit=self.stop_event.set,
                on_show=lambda: self.ui.show(),
            )
            if not self.tray.start():
                self.tray = None

        self.ui.wake_requested = wake
        ui_ok = False if self.args.no_window else self.ui.start()
        if ui_ok and self.config.start_minimized:
            self.ui.after(200, self.ui.minimise)

        if self.args.open_settings and ui_ok:
            self.ui.open_settings()

        # Close to the tray only when the tray icon is really on screen;
        # otherwise closing the window has to stop the app.
        if self.tray is not None:
            self.ui.close_to_tray = self.tray.wait_visible(2.0)
            if not self.ui.close_to_tray:
                self.tray = None
        else:
            self.ui.close_to_tray = False

        self._start_suppression()

        try:
            self.listener = create_listener(self.session.press, self.session.release)
        except Exception as exc:
            LOGGER.error("could not start the global keyboard listener: %s", exc)
            self._cleanup()
            return 3

        self.ticker = threading.Thread(
            target=tick_loop,
            args=(self.session, self.config.tick_hz, self.stop_event),
            name="cursoriskey-tick",
            daemon=True,
        )
        self.ticker.start()

        LOGGER.info("CursorisKey %s is running", __version__)
        LOGGER.info("  toggle keyboard cursor control: %s", self.config.toggle_hotkey)
        LOGGER.info("  quit: %s", self.config.quit_hotkey)
        LOGGER.info("  config: %s", self.args.config or config_path())

        try:
            if ui_ok:
                def watch() -> None:
                    if self.stop_event.is_set():
                        self.ui.stop()
                        return
                    self.ui.after(100, watch)

                self.ui.after(100, watch)
                self.ui.run()
            else:
                while not self.stop_event.is_set():
                    self.stop_event.wait(0.1)
        finally:
            self._cleanup()
        return 0

    def _cleanup(self) -> None:
        self.stop_event.set()
        for close in (
            lambda: self.listener.stop() if self.listener is not None else None,
            lambda: self.suppressor.stop() if self.suppressor is not None else None,
            lambda: self.tray.stop() if self.tray is not None else None,
            lambda: self.ui.stop() if self.ui is not None else None,
        ):
            try:
                close()
            except Exception:
                pass
        if self.ticker is not None:
            self.ticker.join(timeout=1.0)
        LOGGER.info("CursorisKey stopped")


def platform_notes() -> tuple:
    """Return (fatal message or None, list of warnings) for this session."""
    warnings = []
    fatal = None
    if sys.platform.startswith("linux") and is_wayland():
        if has_x11_display():
            warnings.append(
                "Wayland session detected. Running through XWayland: pointer control "
                "works for X11 windows and may be limited on some desktops."
            )
        else:
            fatal = WAYLAND_HELP
    return fatal, warnings


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(message)s",
        stream=sys.stderr,
    )

    config, warnings = load(args.config)
    for warning in warnings:
        LOGGER.warning("config: %s", warning)

    path = config_path() if args.config is None else args.config
    if args.print_config:
        print("config file: %s" % path)
        for key, value in sorted(config.to_dict().items()):
            print("%s = %s" % (key, value))
        return 0

    if args.selftest:
        from . import selftest

        return selftest.run(config)

    fatal, notes = platform_notes()
    if fatal:
        LOGGER.error(fatal)
        return 4
    for note in notes:
        LOGGER.warning(note)

    app = Application(config, args)
    try:
        signal.signal(signal.SIGINT, lambda *_: app.stop_event.set())
        signal.signal(signal.SIGTERM, lambda *_: app.stop_event.set())
    except (ValueError, AttributeError):
        pass
    return app.run()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
