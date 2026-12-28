

# -- shortcuts made of up to three parts --------------------------------
def test_compose_combo_puts_modifiers_in_a_stable_order():
    from cursoriskey.keys import compose_combo

    assert compose_combo({"shift"}, "H") == "shift+h"
    assert compose_combo({"ctrl", "shift"}, "f") == "ctrl+shift+f"
    assert compose_combo({"alt", "ctrl"}, "space") == "ctrl+alt+space"
    assert compose_combo(set(), "F8") == "f8"


def test_compose_combo_refuses_a_modifier_on_its_own():
    import pytest

    from cursoriskey.keys import compose_combo

    with pytest.raises(ValueError):
        compose_combo({"ctrl"}, "Control_L")


def test_combo_problem_accepts_three_parts_and_refuses_four():
    from cursoriskey.keys import combo_problem

    assert combo_problem("ctrl+f+space") == ""
    assert combo_problem("shift+h") == ""
    assert combo_problem("f8") == ""
    assert combo_problem("ctrl+alt+shift+f") != ""


def test_combo_problem_explains_the_common_mistakes():
    from cursoriskey.keys import combo_problem

    assert combo_problem("ctrl+alt") != ""
    assert combo_problem("ctrl+ctrl") != ""
    assert combo_problem("ctrl+f", reserved=["<ctrl>+<alt>+q"]) == ""
    assert combo_problem("ctrl+alt+q", reserved=["<ctrl>+<alt>+q"]) != ""
