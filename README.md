# CursorisKey

Control the mouse cursor with the keyboard. Press a shortcut to turn cursor
control on, move the pointer with the arrow keys, click, and press Escape to
go back to normal typing.

Small, dependency-light, and built to work the same way on Windows, macOS and
Linux.

## What it does

- **One shortcut turns it on and off** (default `Ctrl+Alt+Space`, `Cmd+Option+Space` on macOS).
- **Arrow keys move the pointer**, at a speed you can change in the config file.
- **Hold an arrow to speed up**: the pointer accelerates while the key is held, up to 4x.
- **Modifiers for precision**: `Shift` is fine movement, `Ctrl` is fast movement.
- **Clicks from the keyboard**: `Space` or `Enter` left-clicks, `Shift+Space` right-clicks.
- **`Escape` leaves the mode**, so the arrow keys go back to the app you are typing in.
- **An on-screen indicator** shows when the mode is on, so it is never a mystery which state you are in.

## Keyboard map

| Key | Action |
| --- | --- |
| `Ctrl+Alt+Space` (`Cmd+Option+Space` on macOS) | Turn keyboard cursor control on or off |
| Arrow keys | Move the pointer (hold to accelerate) |
| `Shift` + arrow | Fine movement (60 px/s by default) |
| `Ctrl` + arrow | Fast movement (900 px/s by default) |
| Two arrows together | Diagonal movement |
| `Space` or `Enter` | Left click |
| `Shift+Space` | Right click |
| `Esc` | Leave the mode |
| `Ctrl+Alt+Q` | Quit the app |

Every binding can be changed in the config file (see below).

## Requirements

- Python 3.10 or newer.
- The `pynput` package (installed with `requirements.txt`).
- The on-screen indicator uses Tk, which ships with the python.org builds on
  Windows and macOS. On Linux it needs the distribution's Tk package
  (`python3-tk` on Debian/Ubuntu). Without Tk the app still runs, it just has
  no indicator and says so at start-up.

## Run it from source

```bash
git clone https://github.com/IGIFI-IT/CursorisKey.git
cd CursorisKey
python -m pip install -r requirements.txt
python -m cursoriskey
```

Options:

```bash
python -m cursoriskey --no-hud        # no on-screen indicator
python -m cursoriskey --print-config  # show the config file path and settings
python -m cursoriskey --verbose       # more logging
```

You can also install it as a command:

```bash
python -m pip install -e .
cursoriskey
```

## Configuration

The first run writes a config file next to your other app settings:

| Platform | Path |
| --- | --- |
| Windows | `%APPDATA%\CursorisKey\config.json` |
| macOS | `~/Library/Application Support/CursorisKey/config.json` |
| Linux | `$XDG_CONFIG_HOME/cursoriskey/config.json` (`~/.config` by default) |

`python -m cursoriskey --print-config` prints the exact path. The file is
plain JSON:

| Setting | Default | Meaning |
| --- | --- | --- |
| `toggle_hotkey` | `<ctrl>+<alt>+space` | Turns the mode on and off |
| `quit_hotkey` | `<ctrl>+<alt>+q` | Stops the app |
| `exit_key` | `esc` | Leaves the mode |
| `left_click` | `["space", "enter"]` | Left click keys |
| `right_click` | `["shift+space"]` | Right click combo |
| `speed` | `240` | Normal speed, pixels per second |
| `fine_speed` | `60` | Speed while `Shift` is held |
| `fast_speed` | `900` | Speed while `Ctrl` is held |
| `acceleration` | `true` | Speed up while an arrow is held |
| `acceleration_delay` | `0.35` | Seconds before acceleration starts |
| `acceleration_max_multiplier` | `4.0` | Acceleration cap |
| `tick_hz` | `60` | How often the pointer is moved |
| `show_hud` | `true` | Show the on-screen indicator |

An unreadable or invalid setting falls back to its default and is reported on
start-up; a broken config file never stops the app from running.

## Platform notes

### Windows

Should work as-is: `pynput` sends cursor movement and clicks through the
normal Windows input API. **Not yet verified on a real Windows machine** -
please open an issue with what you see if something misbehaves.

### macOS

Needs two permissions from the user, both under
**System Settings -> Privacy & Security**:

- **Accessibility** - required to move the cursor and click.
- **Input Monitoring** - required to see the shortcut and the arrow keys.

The app does not ask for these itself yet; grant them to the terminal or the
Python binary you run it from. A build downloaded from the internet may also
need `xattr -dr com.apple.quarantine CursorisKey.app` before macOS will run it.
**Not yet verified on a real Mac** - needs testing.

### Linux

Works on **X11**, which is what `pynput` drives. **Wayland does not let an
application move the pointer**, so the app cannot work there yet; it will start
and the pointer will not move. A Wayland path (through the desktop portal or
`uinput`) is on the roadmap.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
```

The unit tests cover the speed maths, the config handling, the hotkey latch,
the click bindings, the movement engine and the whole key-to-cursor state
machine, using an in-memory fake mouse. They need no display.

There is also a real end-to-end check that starts the app on an X11 display,
presses the shortcut and the arrows with `xdotool`, and confirms the actual
pointer moved, a real click was delivered and the quit shortcut worked:

```bash
bash scripts/e2e_linux.sh          # uses your display, or starts Xvfb itself
```

CI runs the unit tests on Ubuntu, Windows and macOS, and the end-to-end check
on Ubuntu.

## Status

Version 0.1.0. The core is in place and verified on Linux/X11. Not done yet:

- Installers and packaged builds (`.exe`, `.app`, `.AppImage`/`.deb`).
- A settings window; today everything is edited in the config file.
- Key suppression: while the mode is on, the arrow keys still reach the app in
  focus, so a page may scroll while the pointer moves. Suppressing only the
  arrow keys needs a per-platform hook and is the next big item.
- Wayland support, and a "start at login" option.
- The on-screen indicator has not been run on a machine with Tk yet; it is
  written and it degrades cleanly when Tk is missing, but it needs testing.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT, see [LICENSE](LICENSE).
