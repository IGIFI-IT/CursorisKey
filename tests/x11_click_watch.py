"""Watch the X root window for a mouse click (used by scripts/e2e_linux.sh)."""

from __future__ import annotations

import sys
import time

from Xlib import X, display


def main(timeout: float = 5.0) -> int:
    screen = display.Display().screen()
    root = screen.root
    root.change_attributes(event_mask=X.ButtonPressMask)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if root.display.pending_events():
            event = root.display.next_event()
            if event.type == X.ButtonPress:
                print("button %d" % event.detail)
                return 0
        time.sleep(0.02)
    return 1


if __name__ == "__main__":
    sys.exit(main(float(sys.argv[1]) if len(sys.argv) > 1 else 5.0))
