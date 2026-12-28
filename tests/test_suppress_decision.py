"""The decision the keyboard hook makes, tested without Windows.

The hook on Windows used to raise inside the callback, and Windows reads a
raised hook as "swallow this key": the keyboard died while the app was running.
The decision now lives in should_swallow, and the hook itself can only pass a
key on when it fails. These tests pin the decision.
"""

from __future__ import annotations

from cursoriskey.suppress import should_swallow

KEYDOWN = 0x0100
SYSKEYDOWN = 0x0104
KEYUP = 0x0101

RIGHT = 0x27
LETTER_A = 0x41
ESC = 0x1B
ARROWS = {RIGHT, 0x25, 0x26, 0x28}


def test_the_arrow_is_eaten_while_the_mode_is_on():
    assert should_swallow(True, KEYDOWN, RIGHT, ARROWS)


def test_a_letter_is_never_eaten():
    assert not should_swallow(True, KEYDOWN, LETTER_A, ARROWS)


def test_nothing_is_eaten_while_the_mode_is_off():
    assert not should_swallow(False, KEYDOWN, RIGHT, ARROWS)


def test_releasing_a_key_is_left_alone():
    assert not should_swallow(True, KEYUP, RIGHT, ARROWS)


def test_the_alt_arrow_form_is_eaten_too():
    assert should_swallow(True, SYSKEYDOWN, RIGHT, ARROWS)


def test_an_unreadable_key_is_not_eaten():
    assert not should_swallow(True, KEYDOWN, None, ARROWS)


def test_the_exit_key_is_eaten_when_it_is_in_the_set():
    assert should_swallow(True, KEYDOWN, ESC, {ESC})
