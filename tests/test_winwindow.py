"""The Windows window-style bits: taskbar entry, and never stealing focus."""

from cursoriskey import winwindow


def test_appwindow_adds_the_taskbar_bit_and_drops_toolwindow():
    tool_and_popup = winwindow.WS_EX_TOOLWINDOW | 0x00000008  # WS_EX_TOPMOST
    styled = winwindow.with_appwindow(tool_and_popup)
    assert styled & winwindow.WS_EX_APPWINDOW
    assert not styled & winwindow.WS_EX_TOOLWINDOW
    # other bits are kept
    assert styled & 0x00000008


def test_appwindow_is_idempotent():
    once = winwindow.with_appwindow(0)
    assert winwindow.with_appwindow(once) == once


def test_noactivate_sets_noactivate_and_keeps_it_a_tool_window():
    styled = winwindow.with_noactivate(0)
    assert styled & winwindow.WS_EX_NOACTIVATE
    assert styled & winwindow.WS_EX_TOOLWINDOW
    assert not styled & winwindow.WS_EX_APPWINDOW
