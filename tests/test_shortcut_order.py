from types import SimpleNamespace

from cursoriskey import pynput_keyboard
from cursoriskey.hotkey import ComboLatch


def test_modifier_first_fires_and_reverse_does_not():
    latch = ComboLatch("shift+a")
    assert not latch.feed({"shift"}, "shift")
    assert latch.feed({"shift", "a"}, "a")
    latch.feed(set())
    assert not latch.feed({"a"}, "a")
    assert not latch.feed({"a", "shift"}, "shift")


def test_ctrl_letter_is_named_by_the_letter(monkeypatch):
    assert pynput_keyboard.key_name(SimpleNamespace(char="\x02")) == "b"
    monkeypatch.setattr(pynput_keyboard.sys, "platform", "win32")
    assert pynput_keyboard.key_name(SimpleNamespace(char=None, vk=0x42)) == "b"
