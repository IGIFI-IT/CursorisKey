"""Small pieces of control logic kept free of Tk so they can be tested anywhere."""

from __future__ import annotations


def slider_value(x: int, width: int, slider_length: int, low: int = 1, high: int = 10) -> int:
    """Which value a click at ``x`` on a track of ``width`` means.

    The thumb is ``slider_length`` wide and its centre travels from
    ``slider_length / 2`` to ``width - slider_length / 2``, so a click outside
    that span clamps to the nearest end. Tk's own trough click only nudges the
    value by one step, which is not what a click looks like it should do.
    """
    span = max(1, width - slider_length)
    fraction = (float(x) - slider_length / 2.0) / span
    fraction = min(1.0, max(0.0, fraction))
    return int(round(low + fraction * (high - low)))
