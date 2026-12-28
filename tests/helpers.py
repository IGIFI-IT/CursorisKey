"""Small helpers shared by the tests."""

from cursoriskey.backend import FakeMouseBackend
from cursoriskey.config import Config
from cursoriskey.engine import CursorEngine
from cursoriskey.movement import StepCalculator
from cursoriskey.session import Session


class Clock:
    def __init__(self, start: float = 0.0):
        self.now = float(start)

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> float:
        self.now += float(seconds)
        return self.now


def default_config(**overrides):
    # Pin the platform so the defaults (the toggle hotkey differs on macOS)
    # are the same on every runner.
    config, warnings = Config.from_dict(overrides, platform="linux")
    assert not [w for w in warnings if "unknown setting" in w]
    return config


def build_session(config=None, backend=None, clock=None):
    config = config or default_config()
    backend = backend or FakeMouseBackend((100, 100))
    clock = clock or Clock()
    engine = CursorEngine(backend, StepCalculator(config), config.tick_hz)
    session = Session(engine, config, clock=clock)
    return session, backend, clock


def tap(session, *keys):
    """Press and release keys in order."""
    for key in keys:
        session.press(key)
    for key in reversed(keys):
        session.release(key)
