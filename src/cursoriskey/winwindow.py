"""Windows window behaviour that Tk does not expose, kept free of Tk so it can be tested."""

from __future__ import annotations

# Extended window styles (winuser.h)
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_NOACTIVATE = 0x08000000
GWL_EXSTYLE = -20


def with_appwindow(ex_style: int) -> int:
    """Style bits for a borderless window that still gets a taskbar button.

    Tk creates a window with ``overrideredirect`` as a tool/popup window, which
    keeps it out of the taskbar and out of Alt+Tab. Setting WS_EX_APPWINDOW and
    clearing WS_EX_TOOLWINDOW gives the window a normal taskbar entry.
    """
    return (int(ex_style) | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW


def with_noactivate(ex_style: int) -> int:
    """Style bits for a window that never takes keyboard focus.

    The on-screen indicator must not steal focus: if it does, the keys the user
    types go to the indicator instead of their application, which looks exactly
    like a dead keyboard.
    """
    return int(ex_style) | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
