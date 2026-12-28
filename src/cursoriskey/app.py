"""Wiring: config, real backends, the tick loop and the indicator window."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
import time

from . import __version__
from .config import config_path, load
from .engine import CursorEngine
from .hud import Hud
from .movement import StepCalculator
from .pynput_keyboard import create_listener
from .pynput_mouse import create_backend
from .session import Session

LOGGER = logging.getLogger("cursoriskey")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cursoriskey",
        description="Control the mouse cursor with the keyboard.",
    )
    parser.add_argument("--config", metavar="PATH", help="use this config file instead of the default one")
    parser.add_argument("--no-hud", action="store_true", help="do not show the on-screen indicator")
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

    stop = threading.Event()

    def request_stop(*_unused):
        stop.set()

    try:
        signal.signal(signal.SIGINT, request_stop)
        signal.signal(signal.SIGTERM, request_stop)
    except (ValueError, AttributeError):  # not the main thread, or no SIGTERM
        pass

    try:
        backend = create_backend()
    except Exception as exc:
        LOGGER.error("could not reach the mouse: %s", exc)
        return 2

    engine = CursorEngine(backend, StepCalculator(config), config.tick_hz)
    hud = Hud(enabled=config.show_hud and not args.no_hud)
    session = Session(engine, config, on_mode_change=hud.set_active, on_quit=stop.set)

    hud_ok = hud.start()
    if not hud_ok and config.show_hud and not args.no_hud:
        LOGGER.info("the on-screen indicator is off; the app still works")

    try:
        listener = create_listener(session.press, session.release)
    except Exception as exc:
        LOGGER.error("could not start the global keyboard listener: %s", exc)
        hud.stop()
        return 3

    ticker = threading.Thread(
        target=tick_loop,
        args=(session, config.tick_hz, stop),
        name="cursoriskey-tick",
        daemon=True,
    )
    ticker.start()

    LOGGER.info("CursorisKey %s is running", __version__)
    LOGGER.info("  toggle keyboard cursor control: %s", config.toggle_hotkey)
    LOGGER.info("  quit: %s", config.quit_hotkey)
    LOGGER.info("  config: %s", path)

    try:
        if hud_ok and hud.root is not None:
            def watch() -> None:
                if stop.is_set():
                    hud.stop()
                    return
                hud.root.after(100, watch)

            hud.root.after(100, watch)
            hud.run()
        else:
            while not stop.is_set():
                stop.wait(0.1)
    finally:
        stop.set()
        try:
            listener.stop()
        except Exception:
            pass
        hud.stop()
        ticker.join(timeout=1.0)
        LOGGER.info("CursorisKey stopped")

    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
