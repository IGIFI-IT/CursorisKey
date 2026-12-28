import pytest

from cursoriskey.keys import BindingTable, combo_main_key, normalize, parse_combo


def test_parse_combo_strips_angle_brackets_and_aliases():
    assert parse_combo("<ctrl>+<alt>+space") == frozenset({"ctrl", "alt", "space"})
    assert parse_combo("Control+Option+Spacebar") == frozenset({"ctrl", "alt", "space"})
    assert parse_combo("cmd+shift+k") == frozenset({"cmd", "shift", "k"})


def test_combo_main_key_is_the_last_key():
    assert combo_main_key("shift+space") == "space"
    assert combo_main_key("<ctrl>+<alt>+q") == "q"


def test_empty_combo_is_rejected():
    with pytest.raises(ValueError):
        parse_combo("")
    with pytest.raises(ValueError):
        parse_combo("+")


def test_normalize_aliases():
    assert normalize("Escape") == "esc"
    assert normalize("return") == "enter"
    assert normalize("<Cmd>") == "cmd"
    assert normalize("Right") == "right"


def test_binding_table_prefers_the_more_specific_combo():
    table = BindingTable({"left_click": ["space", "enter"], "right_click": "shift+space"})
    assert table.lookup("space", {"space"}) == "left_click"
    assert table.lookup("space", {"space", "shift"}) == "right_click"
    assert table.lookup("enter", {"enter"}) == "left_click"
    assert table.lookup("a", {"a"}) is None


def test_binding_table_accepts_a_single_string():
    table = BindingTable({"right_click": "shift+space"})
    assert table.lookup("space", {"shift", "space"}) == "right_click"
    assert table.lookup("space", {"space"}) is None
