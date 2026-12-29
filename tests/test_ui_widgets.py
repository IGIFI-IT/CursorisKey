"""Window regressions that need a real display (run under Xvfb in CI).

Skipped on a machine with no display, so the plain unit-test job still runs
everywhere. The Linux end-to-end job runs this file under `xvfb-run`.
"""

import pytest

from cursoriskey.config import Config
from cursoriskey.theme import palette

tk = pytest.importorskip("tkinter")


@pytest.fixture()
def root():
    try:
        window = tk.Tk()
    except Exception as exc:  # no display
        pytest.skip("no display: %s" % exc)
    window.geometry("520x360+40+40")
    window.update()
    yield window
    try:
        window.destroy()
    except Exception:
        pass


def colours(theme="light", accent="blue"):
    return palette(theme, accent, False)


# -- the switch reads as a switch ----------------------------------------
def test_toggle_knob_is_visible_against_the_track(root):
    from cursoriskey import widgets

    for theme in ("light", "dark"):
        table = colours(theme)
        switch = widgets.Toggle(root, table, value=True)
        switch.update_idletasks()
        shapes = [i for i in switch.find_all() if switch.type(i) in ("polygon", "oval")]
        assert len(shapes) >= 2, "the switch drew nothing"
        fills = [switch.itemcget(i, "fill") for i in shapes]
        assert "#ffffff" in fills, "no knob drawn"
        assert table["accent"] in fills, "the track is not in the accent colour"
        switch.destroy()


def test_toggle_changes_state_on_click(root):
    from cursoriskey import widgets

    seen = []
    switch = widgets.Toggle(root, colours(), value=False, command=seen.append)
    switch.pack(anchor="w", padx=10, pady=10)
    root.update()
    switch.event_generate("<Button-1>", x=5, y=9)
    root.update()
    assert switch.value is True
    assert seen == [True]
    switch.destroy()


# -- the slider goes where it is clicked, and follows a drag -------------
def test_slider_click_jumps_to_the_clicked_value(root):
    from cursoriskey import widgets

    slider = widgets.Slider(root, colours(), 1)
    slider.pack(fill="x", padx=10, pady=10)
    root.update()
    width = slider.winfo_width()
    assert width > 40
    slider.event_generate("<ButtonPress-1>", x=width - 2, y=10)
    root.update()
    slider.event_generate("<ButtonRelease-1>", x=width - 2, y=10)
    root.update()
    assert slider.get() >= 8
    slider.destroy()


def test_slider_handle_follows_a_drag(root):
    from cursoriskey import widgets

    slider = widgets.Slider(root, colours(), 5)
    slider.pack(fill="x", padx=10, pady=10)
    root.update()
    width = slider.winfo_width()
    slider.event_generate("<ButtonPress-1>", x=int(width * 0.45), y=10)
    root.update()
    for fraction in (0.6, 0.75, 0.9):
        slider.event_generate("<B1-Motion>", x=int(width * fraction), y=10)
        root.update()
    slider.event_generate("<ButtonRelease-1>", x=int(width * 0.9), y=10)
    root.update()
    assert slider.get() >= 8
    slider.destroy()


def test_a_click_without_movement_still_jumps(root):
    from cursoriskey import widgets

    slider = widgets.Slider(root, colours(), 5)
    slider.pack(fill="x", padx=10, pady=10)
    root.update()
    slider.event_generate("<ButtonPress-1>", x=4, y=10)
    root.update()
    slider.event_generate("<ButtonRelease-1>", x=4, y=10)
    root.update()
    assert slider.get() == 1
    slider.destroy()


# -- the speed number on the main window follows the slider --------------
def test_value_label_follows_the_slider(root):
    from cursoriskey import widgets

    label = widgets.ValueLabel(root, colours(), 5)
    slider = widgets.Slider(root, colours(), 5, command=label.set)
    slider.pack(fill="x", padx=10, pady=10)
    label.pack()
    root.update()
    slider.event_generate("<ButtonPress-1>", x=slider.winfo_width() - 2, y=10)
    root.update()
    assert label.cget("text") == "10 / 10"
    slider.destroy()
    label.destroy()


# -- a theme change shows up without a restart ---------------------------
def test_saving_a_new_theme_redraws_the_window(tmp_path, monkeypatch):
    from cursoriskey import ui as ui_module

    monkeypatch.setattr(ui_module, "set_autostart", lambda enabled: (True, "ok"))
    config, _ = Config.from_dict({"theme": "light"}, platform="linux")
    window = ui_module.Ui(config=config, session=None, path=tmp_path / "config.json")
    if not window.start():
        pytest.skip("no usable display for a Tk window")
    try:
        window._root.update()
        assert window._root.cget("bg") == colours("light")["window"]
        dark, _ = Config.from_dict({"theme": "dark", "accent": "red"}, platform="linux")
        window._save(dark, [])
        window._root.update()
        assert window._root.cget("bg") == colours("dark", "red")["window"]
    finally:
        try:
            window._root.destroy()
        except Exception:
            pass


# -- the theme row and the accent dots report what was picked ------------
def test_theme_cards_pick_a_theme_and_an_accent(root):
    from cursoriskey import widgets

    picked = []
    cards = widgets.ThemeCards(root, colours(), "light", "blue",
                               command=lambda theme, accent: picked.append((theme, accent)))
    cards.pack()
    root.update()
    # The second card is Dark; the fourth is Purple.
    cards.event_generate("<Button-1>", x=widgets.ThemeCards.CARD_W + 5, y=20)
    root.update()
    assert picked[-1][0] == "dark"
    cards.event_generate("<Button-1>", x=(widgets.ThemeCards.CARD_W + 3) * 3 + 5, y=20)
    root.update()
    assert picked[-1] == ("purple", "blue"), "a coloured card sets the theme itself"
    cards.destroy()


def test_accent_dots_pick_an_accent(root):
    from cursoriskey import widgets
    from cursoriskey.theme import ACCENT_ORDER

    picked = []
    dots = widgets.Swatches(root, colours(), "blue", ACCENT_ORDER, command=picked.append)
    dots.pack()
    root.update()
    dots.event_generate("<Button-1>", x=widgets.Swatches.SPACING + 4, y=12)
    root.update()
    assert picked == ["teal"]
    dots.destroy()
