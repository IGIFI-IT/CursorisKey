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
def test_toggle_knob_is_visible_against_the_card(root):
    from cursoriskey import widgets

    for theme in ("light", "dark"):
        table = colours(theme)
        switch = widgets.Toggle(root, table, value=True)
        switch.update_idletasks()
        items = switch.find_all()
        assert items, "the switch drew nothing"
        # Every piece has to differ from the card behind it, or the knob
        # disappears: white on white is what made it look broken.
        for item in items:
            fill = switch.itemcget(item, "fill")
            outline = switch.itemcget(item, "outline")
            assert fill != table["card"] or outline != table["card"]
        knobs = [i for i in items if switch.itemcget(i, "fill") == "#ffffff"]
        assert knobs, "no knob drawn"
        for knob in knobs:
            assert switch.itemcget(knob, "outline") not in ("", "#ffffff", table["card"])
        switch.destroy()


def test_toggle_changes_state_on_click(root):
    from cursoriskey import widgets

    seen = []
    switch = widgets.Toggle(root, colours(), value=False, command=seen.append)
    switch.pack(anchor="w", padx=10, pady=10)
    root.update()
    switch.event_generate("<Button-1>", x=5, y=10)
    root.update()
    assert switch.value is True
    assert seen == [True]
    switch.destroy()


# -- the switch reads as a switch ----------------------------------------
def test_toggle_knob_is_visible_against_the_card(root):
    from cursoriskey import widgets

    for theme in ("light", "dark"):
        table = colours(theme)
        switch = widgets.Toggle(root, table, value=True)
        switch.update_idletasks()
        items = switch.find_all()
        assert items, "the switch drew nothing"
        # Every piece has to differ from the card behind it, or the knob
        # disappears: white on white is what made it look broken.
        for item in items:
            fill = switch.itemcget(item, "fill")
            outline = switch.itemcget(item, "outline")
            assert fill != table["card"] or outline != table["card"]
        knobs = [i for i in items if switch.itemcget(i, "fill") == "#ffffff"]
        assert knobs, "no knob drawn"
        for knob in knobs:
            assert switch.itemcget(knob, "outline") not in ("", "#ffffff", table["card"])
        switch.destroy()


def test_toggle_changes_state_on_click(root):
    from cursoriskey import widgets

    seen = []
    switch = widgets.Toggle(root, colours(), value=False, command=seen.append)
    switch.pack(anchor="w", padx=10, pady=10)
    root.update()
    switch.event_generate("<Button-1>", x=5, y=10)
    root.update()
    assert switch.value is True
    assert seen == [True]
    switch.destroy()


# -- a click on the slider goes to the click -----------------------------
def test_slider_click_jumps_to_the_clicked_value(root):
    from cursoriskey import widgets

    slider = widgets.Slider(root, colours(), 1)
    slider.pack(fill="x", padx=10, pady=10)
    root.update()
    width = slider.scale.winfo_width()
    assert width > 40
    slider.scale.event_generate("<ButtonPress-1>", x=width - 2, y=5)
    root.update()
    slider.scale.event_generate("<ButtonRelease-1>", x=width - 2, y=5)
    root.update()
    assert slider.get() >= 8
    slider.destroy()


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
        dark, _ = Config.from_dict({"theme": "dark", "accent": "magenta"}, platform="linux")
        window._save(dark, [])
        window._root.update()
        assert window._root.cget("bg") == colours("dark", "magenta")["window"]
    finally:
        try:
            window._root.destroy()
        except Exception:
            pass


# -- the slider follows a drag, and a click still jumps ------------------
def test_slider_handle_follows_a_drag(root):
    from cursoriskey import widgets

    slider = widgets.Slider(root, colours(), 5)
    slider.pack(fill="x", padx=10, pady=10)
    root.update()
    width = slider.scale.winfo_width()
    slider.scale.event_generate("<ButtonPress-1>", x=int(width * 0.45), y=5)
    root.update()
    for frac in (0.6, 0.75, 0.9):
        slider.scale.event_generate("<B1-Motion>", x=int(width * frac), y=5)
        root.update()
    slider.scale.event_generate("<ButtonRelease-1>", x=int(width * 0.9), y=5)
    root.update()
    assert slider.get() >= 8
    slider.destroy()


def test_a_click_without_movement_still_jumps(root):
    from cursoriskey import widgets

    slider = widgets.Slider(root, colours(), 5)
    slider.pack(fill="x", padx=10, pady=10)
    root.update()
    width = slider.scale.winfo_width()
    slider.scale.event_generate("<ButtonPress-1>", x=4, y=5)
    root.update()
    slider.scale.event_generate("<ButtonRelease-1>", x=4, y=5)
    root.update()
    assert slider.get() == 1
    slider.destroy()


# -- showing the window puts it in front ---------------------------------
def test_show_raises_a_hidden_window(root, tmp_path, monkeypatch):
    from cursoriskey import ui as ui_module

    monkeypatch.setattr(ui_module, "set_autostart", lambda enabled: (True, "ok"))
    config, _ = Config.from_dict({}, platform="linux")
    window = ui_module.Ui(config=config, session=None, path=tmp_path / "c.json")
    if not window.start():
        pytest.skip("no usable display for a Tk window")
    try:
        window._root.update()
        window.hide()
        window._root.update()
        assert window._root.state() == "withdrawn"
        window.show()
        window._root.update()
        assert window._root.state() == "normal"
    finally:
        try:
            window._root.destroy()
        except Exception:
            pass


# -- every screen lives in the same window -------------------------------
def test_settings_opens_inside_the_main_window(tmp_path, monkeypatch):
    from cursoriskey import ui as ui_module

    monkeypatch.setattr(ui_module, "set_autostart", lambda enabled: (True, "ok"))
    config, _ = Config.from_dict({}, platform="linux")
    window = ui_module.Ui(config=config, session=None, path=tmp_path / "c.json")
    if not window.start():
        pytest.skip("no usable display for a Tk window")
    try:
        window._root.update()
        def toplevels():
            return [w for w in window._root.winfo_children() if w.winfo_class() == "Toplevel"]
        before = len(toplevels())
        window._open_settings()
        window._root.update()
        assert len(toplevels()) == before, "settings opened a second window"
        assert window._settings is not None
        assert window._settings.window.winfo_toplevel() is window._root
        window._show_main()
        window._root.update()
        assert window._settings is None
        assert len(toplevels()) == before
    finally:
        try:
            window._root.destroy()
        except Exception:
            pass
