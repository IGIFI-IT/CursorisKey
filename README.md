# CursorisKey

Control the mouse cursor with the keyboard. Press `F8` to turn cursor control
on, move the pointer with the arrow keys, click with `Space`, and press `Esc`
to go back to normal typing. There are builds for **Windows** and **Linux**
today. The macOS code is in the repository but there is no macOS build yet:
GitHub never gave this repository a macOS runner.

## Download

| Your system | Download | What you get |
| --- | --- | --- |
| **Windows** | [Download for Windows](https://github.com/IGIFI-IT/CursorisKey/releases/latest/download/CursorisKey-windows-x86_64.exe) | one `.exe`, no installer |
| **macOS** | [no macOS file yet](https://github.com/IGIFI-IT/CursorisKey/releases) | not built: no macOS runner, so nothing to download |
| **Linux** | [Download for Linux](https://github.com/IGIFI-IT/CursorisKey/releases/latest/download/CursorisKey-linux-x86_64) | one executable, X11 only |

The Windows and Linux links go straight to the newest release. There is no
macOS file at all: GitHub did not give the last builds a macOS runner, so the
macOS row links to the [releases page](https://github.com/IGIFI-IT/CursorisKey/releases)
instead of a file that would 404. The builds come from the repository's own
`Build` workflow, which runs on every `v*` tag.

### First run

**Windows** - run `CursorisKey-windows-x86_64.exe`. SmartScreen may warn
because the build is not code signed: choose *More info* then *Run anyway*.
Press `F8`, move with the arrow keys, press `F8` again to stop.

**macOS** - there is nothing to download yet. If you build it yourself from
source (`python scripts/build_binary.py`), the first launch asks for two
permissions under **System Settings -> Privacy & Security**: **Accessibility**
(to move the pointer and swallow the keys) and **Input Monitoring** (to see the
shortcut). If macOS refuses to open the app, run
`xattr -dr com.apple.quarantine CursorisKey.app`. It is not signed or notarised,
and it has never been run: see the macOS note below.

**Linux** - `chmod +x CursorisKey-linux-x86_64 && ./CursorisKey-linux-x86_64`.
It needs an **X11** session. Wayland does not let an application move the
pointer: the app detects that and tells you, and XWayland is the fallback.

## What it does

- **One key turns it on and off**: `F8` by default, changeable in Settings.
- **Arrow keys move the pointer**, at a speed you set in the settings window.
- **Hold an arrow to speed up**: the pointer accelerates while the key is held, up to 4x.
- **Modifiers for precision**: `Shift` is fine movement, `Ctrl` is fast movement.
- **Clicks from the keyboard**: `Space` or `Enter` left-clicks, `Shift+Space` right-clicks.
- **`Escape` leaves the mode**, so the arrow keys go back to the app you are typing in.
- **The keys are swallowed while the mode is on**, so the page behind does not
  scroll while the pointer moves. This can be turned off in the settings.
- **An on-screen indicator** shows when the mode is on, and a **tray icon**
  opens the settings or turns the mode on and off.

## Keyboard map

| Key | Action |
| --- | --- |
| `F8` | Turn keyboard cursor control on or off |
| Arrow keys | Move the pointer (hold to accelerate) |
| `Shift` + arrow | Fine movement (60 px/s by default) |
| `Ctrl` + arrow | Fast movement (900 px/s by default) |
| Two arrows together | Diagonal movement |
| `Space` or `Enter` | Left click |
| `Shift+Space` | Right click |
| `Esc` | Leave the mode |
| `Ctrl+Alt+Q` | Quit the app |

Everything above can be changed in the settings window or in the config file.

## Run from source

Needs Python 3.10 or newer. This is the developer path; for the normal
install use the download links at the top.

```bash
git clone https://github.com/IGIFI-IT/CursorisKey.git
cd CursorisKey
python -m pip install -r requirements.txt
python -m cursoriskey
```

Or install it as a command:

```bash
python -m pip install -e .
cursoriskey
```

Command line options:

```bash
cursoriskey --print-config     # show the config file path and settings
cursoriskey --selftest         # run the self check and print JSON
cursoriskey --no-hud           # no on-screen indicator
cursoriskey --no-tray          # no tray icon
cursoriskey --no-window        # no control window (hotkeys only)
cursoriskey --open-settings    # start with the settings window open
cursoriskey --verbose          # more logging
```

## Settings

The windows follow the project's design: the main window has the status pill,
Start/Stop, the activation shortcut, the cursor speed slider and the arrow key
hint; **Settings** has cursor control, startup and appearance, plus an
**Updates** section; **Help** answers the three common questions and opens
**About**. Settings opens from the app window and from the tray icon, and it
saves to the same JSON file the app reads at start-up:

| Platform | Path |
| --- | --- |
| Windows | `%APPDATA%\CursorisKey\config.json` |
| macOS | `~/Library/Application Support/CursorisKey/config.json` |
| Linux | `$XDG_CONFIG_HOME/cursoriskey/config.json` (`~/.config` by default) |

`cursoriskey --print-config` prints the exact path. The file is plain JSON:

| Setting | Default | Meaning |
| --- | --- | --- |
| `toggle_hotkey` | `f8` | Turns the mode on and off |
| `quit_hotkey` | `<ctrl>+<alt>+q` | Stops the app |
| `exit_key` | `esc` | Leaves the mode |
| `left_click` | `["space", "enter"]` | Left click keys |
| `right_click` | `["shift+space"]` | Right click combo |
| `speed_level` | `5` | Slider position 1-10; 60 px/s per step |
| `speed` | `300` | Normal speed, px/s (kept in step with the slider) |
| `launch_at_login` | `false` | Start CursorisKey when you sign in |
| `start_minimized` | `false` | Start with the window hidden |
| `theme` | `system` | `light`, `dark` or `system` |
| `accent` | `blue` | `blue`, `green`, `purple` or `magenta` |
| `fine_speed` | `60` | Speed while `Shift` is held |
| `fast_speed` | `900` | Speed while `Ctrl` is held |
| `acceleration` | `true` | Speed up while an arrow is held |
| `acceleration_delay` | `0.35` | Seconds before acceleration starts |
| `acceleration_max_multiplier` | `4.0` | Acceleration cap |
| `tick_hz` | `60` | How often the pointer is moved |
| `show_hud` | `true` | Show the on-screen indicator |
| `suppress_keys` | `true` | Keep the mode's keys from reaching other apps |

An invalid value falls back to its default and is reported at start-up; a
broken config file never stops the app from running.

## Platform notes

### Windows

Built and smoke tested on a real Windows runner: the app starts, the keyboard
listener comes up, the mode turns on, movement is computed and reaches the
mouse backend, and the low-level keyboard hook that swallows the keys installs.
Moving a real pointer with a real keyboard has not been tried by hand on
Windows yet; please open an issue with what you see.

### macOS

**Supported in the code, never built, never run.** The macOS backend, the
Quartz key suppression and the login item are written and covered by the unit
tests, but GitHub never gave this repository a macOS runner: the build jobs sat
in the queue and were then cancelled. The one macOS smoke check that did get a
runner crashed with a segmentation fault inside `--selftest` before printing a
result, so there is an open macOS bug and no macOS build. Treat macOS as
unverified; the check can be started by hand from the Actions tab (`macOS
check`).

When it does run, two permissions are needed, both under
**System Settings -> Privacy & Security**:

- **Accessibility** - to move the cursor, click, and swallow the keys.
- **Input Monitoring** - to see the shortcut and the arrow keys.

Without Accessibility, macOS refuses the event tap, so the app logs that key
suppression is off and keeps working without it.

### Linux

Works on **X11**, and this is the platform the end-to-end tests run on: a real
pointer is moved, a real click is delivered, and the arrow keys are confirmed
to be swallowed while the mode is on.

Wayland does not let an application move the pointer. The app detects a Wayland
session:

- Wayland **with** XWayland (the usual case, `DISPLAY` is set) - it warns and
  keeps running; pointer control works for X11 windows and some desktops limit
  it further.
- Wayland **without** X11 - it stops with a message that explains the two ways
  forward: log in to an X11 session, or run it against XWayland.

## How it is tested

```bash
python -m pip install -r requirements-dev.txt
python -m pytest                # unit tests, no display needed
bash scripts/e2e_linux.sh       # real pointer, real click, on X11
bash scripts/e2e_suppression.sh # keys swallowed while the mode is on
python -m cursoriskey --selftest
```

- **Unit tests** cover the speed maths, the config, the hotkey latch, the click
  bindings, the movement engine, the whole key-to-cursor state machine, the
  suppression key list and the window fallback. They use an in-memory mouse and
  need no display.
- **`scripts/e2e_linux.sh`** starts the app on an X11 display, presses the
  shortcut and the arrows with `xdotool`, and checks that the pointer moved, a
  real click reached the X server, Escape stopped the pointer and the quit
  shortcut closed the app.
- **`scripts/e2e_suppression.sh`** opens a second window that records the keys
  it receives, and checks that the arrow key reaches it while the mode is off
  and does not reach it while the mode is on.
- **`cursoriskey --selftest`** is the smoke test CI runs on Ubuntu and
  Windows. It proves the mouse backend loads, the listener starts, the mode turns
  on, movement is computed and applied, a click goes through, whether key
  suppression could start, and whether Tk is there. It cannot prove that a
  person pressing the keys on a real desktop sees the pointer move; that needs
  a machine with a keyboard and a screen.

CI runs the unit tests on Ubuntu and Windows (Python 3.10 and 3.12), the
smoke test on both, and both X11 end-to-end scripts on Ubuntu. macOS is not in
CI: GitHub cancels the macOS runners on this account, which turned every run red
for a reason that had nothing to do with the code. The `macOS check` workflow
runs the same tests there when someone starts it by hand.

## Building a standalone binary

```bash
python -m pip install pyinstaller
python scripts/build_binary.py
```

The result lands in `dist/`: `CursorisKey.exe` on Windows, `CursorisKey.app` on
macOS, `CursorisKey` on Linux. PyInstaller cannot cross compile, so each build
runs on its own system - the `Build` workflow does exactly that and publishes
the files on a `v*` tag. It stamps the tag into the version the app reports, so
the app knows which release it came from. Windows and Linux build every time;
the macOS job has never been given a runner.

## Updates

The Settings window shows the version you are running and has a **Check for
updates** button. It asks GitHub for the newest release, and only if you press
**Download and install** does it fetch the file for your system, check the
size, and replace this copy. It never restarts itself and never touches the
running app until a complete download is on disk, so a dropped connection
leaves the app exactly as it was. Run from source, it tells you to download
the release by hand instead.

## What works, what is planned, what is not available

**Implemented and tested on Linux/X11:** the shortcut, arrow-key movement with
the speed slider and acceleration, left and right click, Escape, key
suppression, the on-screen indicator, the compact main window with Start/Stop,
Settings (shortcut, speed, theme, accent colour, start at sign-in, start
minimized), Help, About, the update check and notice, start at sign-in, and the
self check. All of it has unit tests; the pointer, the click and the key
suppression were driven end to end on a real X server.

**Built, but not yet tried by hand on real hardware:** the Windows build. It
is produced by the `Build` workflow and passes the unit tests and the smoke test
on the Windows runner, but nobody has yet pressed the keys on a Windows desktop
with a real mouse. Treat it as untested there and report what happens.

**macOS:** in the code, not built, not run. There is no macOS file in the
release because GitHub never gave the build a macOS runner.

**Planned, not implemented:** code signing and notarisation (so the download
stops warning), `.deb` and `.AppImage` packages, and Wayland support through a
portal or `uinput`.

**Not available:** pointer control on a pure Wayland session (the compositor
does not allow it), and any build when GitHub does not provide the runner for
that system.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT, see [LICENSE](LICENSE).
