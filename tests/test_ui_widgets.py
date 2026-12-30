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


# -- the shortcut chip shows the whole combination ------------------------
def test_the_shortcut_chip_grows_to_fit_a_multi_key_combination(root):
    """The client's report: Ctrl+Shift+P was cut off in the narrow chip."""
    from cursoriskey import widgets

    chip = widgets.Chip(root, colours(), "F8", height=28)
    chip.pack()
    root.update_idletasks()
    narrow = int(chip["width"])
    assert narrow >= 44

    chip.set_text("Ctrl+Shift+P")
    root.update_idletasks()
    wide = int(chip["width"])
    assert wide > narrow, "the chip kept its width and cut the combination off"

    import tkinter.font as tkfont

    needed = tkfont.Font(font=widgets.font(chip.font_size)).measure("Ctrl+Shift+P")
    assert wide >= needed, "the chip is still narrower than the text it holds"


def test_the_settings_screen_previews_a_picked_theme(root):
    """Picking a theme has to reach the window at once, not wait for Save."""
    from cursoriskey.config import Config
    from cursoriskey.ui import SettingsWindow

    config, _ = Config.from_dict({}, platform="linux")
    seen = []
    window = SettingsWindow(
        root, config, lambda *_args: None, colours(), "0.2.7",
        on_preview=lambda theme, accent: seen.append((theme, accent)),
    )
    try:
        window._theme_picked("red", "blue")
        assert seen == [("red", "blue")], "picking a theme told nobody"
        window._accent_picked("teal")
        assert seen[-1] == ("red", "teal"), "picking a colour told nobody"
        draft = window.draft()
        assert draft["theme"] == "red" and draft["accent"] == "teal"
    finally:
        window.window.destroy()


def test_the_settings_screen_keeps_an_unsaved_edit_when_it_is_redrawn(root):
    """A theme preview redraws the screen; the half-finished edit must survive."""
    from cursoriskey.config import Config
    from cursoriskey.ui import SettingsWindow

    config, _ = Config.from_dict({"start_minimized": False}, platform="linux")
    first = SettingsWindow(root, config, lambda *_args: None, colours(), "0.2.7")
    first._minimized.set(True)
    draft = first.draft()
    first.window.destroy()

    second = SettingsWindow(root, config, lambda *_args: None, colours(), "0.2.7",
                            draft=draft)
    try:
        assert second._minimized.get() is True, "the unsaved switch was thrown away"
        assert second.draft()["start_minimized"] is True
    finally:
        second.window.destroy()


# -- the Settings screen does not repeat the main window ------------------
def test_settings_keeps_only_the_things_the_main_window_does_not_have(root):
    """The design puts the shortcut and the speed on the main window only."""
    from cursoriskey.config import Config
    from cursoriskey.ui import SettingsWindow

    config, _ = Config.from_dict({}, platform="linux")
    window = SettingsWindow(root, config, lambda *_args: None, colours(), "0.2.8")
    try:
        assert not hasattr(window, "_slider"), "Settings still has a speed slider"
        assert not hasattr(window, "_chip"), "Settings still has a shortcut chip"
        assert window._theme is not None and window._accent is not None
    finally:
        window.window.destroy()


# -- a coloured theme repaints the window itself --------------------------
def test_every_theme_changes_the_window_background():
    """The client's report: only the slider changed colour, not the window."""
    from cursoriskey.theme import THEMES, palette

    seen = {}
    for name, _label, _card, _dot in THEMES:
        colours = palette(name, "blue", False)
        seen[name] = colours["window"]
        assert colours["card"] != palette("light", "blue", False)["card"] or name == "light", (
            "the card of theme %s is still the plain light card" % name)
    assert len(set(seen.values())) == len(seen), "two themes share the same window colour"
    for name in ("green", "purple", "red", "blue", "yellow"):
        colours = palette(name, "blue", False)
        assert colours["window"] != "#f8f9fb", "theme %s does not change the window" % name
        assert colours["card"] != "#ffffff", "theme %s does not change the card" % name


# -- the About screen answers at once -------------------------------------
def test_the_about_dates_are_worked_out_once_and_never_with_git_in_a_build(monkeypatch):
    from cursoriskey import buildinfo

    calls = []
    monkeypatch.setattr(buildinfo, "_from_git", lambda: calls.append(1) or ("2026-01-01", "2026-02-02"))
    monkeypatch.setattr(buildinfo, "_CACHE", None)
    monkeypatch.setattr(buildinfo, "CREATED", "2026-03-03")
    monkeypatch.setattr(buildinfo, "LAST_UPDATED", "2026-04-04")
    monkeypatch.setattr(buildinfo.sys, "frozen", True, raising=False)

    first = buildinfo.dates()
    second = buildinfo.dates()
    assert first == ("2026-03-03", "2026-04-04")
    assert first is second or first == second
    assert calls == [], "a frozen build ran git to work out the dates"
