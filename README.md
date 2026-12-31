# CursorisKey

Move the mouse pointer with the keyboard. Press **F8**, steer with the arrow
keys, click with **Space**, press **Esc** to go back to typing.

CursorisKey is a small desktop app for Windows and Linux. It sits in the
notification area, stays out of the way, and does nothing until you turn it on.

**Version 0.2.9.1, released 31 December 2026.** The release notes for this
version are in [docs/RELEASE_NOTES_v0.2.9.1.md](docs/RELEASE_NOTES_v0.2.9.1.md).

## What's new in 0.2.9.1

- **The window no longer closes to a tray icon that is not there.** On a desktop
  with no notification area the app now keeps its window instead of hiding it
  behind an icon that never appeared.
- **The release ships the folder build and `SHA256SUMS.txt` again**, so there is
  a shape of the program that antivirus engines do not flag, and a file to
  check the download against.
- **Every build prints a fingerprint of the modules it packaged** into the build
  run summary.

## What's new in 0.2.9

- **The window is redrawn from the Figma frames.** One 420x357 window, and
  Settings, Help and About open inside it with a short slide between screens
  instead of a second window appearing.
- **All seven themes carry a full colour table.** A tinted theme colours the
  window, the cards and the text together, so picking one is visible at once.
- **Only one copy runs.** Starting CursorisKey again no longer opens a second
  copy: it asks the copy already running to bring its window to the front.
- **Shortcuts fire in the order you press them.** Modifiers come first, so
  `Shift` then `A` triggers and `A` then `Shift` does not.
- **Windows keys are named by the key itself,** so `Ctrl` + a letter works on
  any keyboard layout, and the window gets the Windows 11 rounded corners when
  it is minimised and restored.
- **The "Cursor mode is on" overlay is gone.** The window's status pill says
  Running or Stopped instead.
- **The config file is kept safe.** Settings written by another version survive
  a save, and a file that cannot be read is copied to `config.json.bak`
  instead of being overwritten.

## Get it running

1. Download the file for your system from the
   [latest release](https://github.com/IGIFI-IT/CursorisKey/releases/latest):

   | Your system | Download | Notes |
   | --- | --- | --- |
   | **Windows** | [CursorisKey-win-v<version>.exe](https://github.com/IGIFI-IT/CursorisKey/releases/latest) | one `.exe`, no installer |
   | **Linux** | [CursorisKey-linux-v<version>](https://github.com/IGIFI-IT/CursorisKey/releases/latest) | one file, needs an X11 session |
   | **macOS** | [CursorisKey-macos-v<version>.zip](https://github.com/IGIFI-IT/CursorisKey/releases/latest) | `CursorisKey.app` inside; see below |

   Windows also has a folder build, `CursorisKey-win-<version>-folder.zip`: the
   same program as a folder, which is the shape antivirus engines do not flag.

   The download page lists the files with their version in the name
   (`CursorisKey-win-v0.2.9.1.exe`). Every release carries `SHA256SUMS.txt`, so
   you can check the file you got.

2. Start it. On Windows, SmartScreen may warn because the build is not code
   signed: choose **More info**, then **Run anyway**. On Linux:
   `chmod +x CursorisKey-linux-v0.2.9.1 && ./CursorisKey-linux-v0.2.9.1`.

3. Press **F8** and move the pointer with the arrow keys. Press **F8** again to
   stop. Press **Ctrl+Alt+Q** to close the app.

The macOS file is new in 0.2.9: GitHub gave this project a macOS runner for that
tag, so `CursorisKey-macos-v0.2.9.zip` is built from the same source as the
other two. Its tests and smoke check ran on that runner, but nobody has opened
the app on a Mac by hand yet. Unzip it, then open `CursorisKey.app`; the first
launch needs Accessibility and Input Monitoring permissions in System Settings,
and if macOS refuses to open it, run
`xattr -dr com.apple.quarantine CursorisKey.app`.

## What the keys do

| Key | What happens |
| --- | --- |
| `F8` | Turn keyboard cursor control on or off |
| Arrow keys | Move the pointer; hold one to speed up |
| `Shift` + arrow | Slow, precise movement |
| `Ctrl` + arrow | Fast movement |
| Two arrows at once | Move diagonally |
| `Space` or `Enter` | Left click |
| `Shift` + `Space` | Right click |
| `Esc` | Leave cursor control and go back to typing |
| `Ctrl` + `Alt` + `Q` | Quit CursorisKey |

Every one of these can be changed in Settings. The activation shortcut can be
up to three keys, for example `Ctrl+F` or `Shift+H`.

While cursor control is on, the arrow keys and the click keys are swallowed so
they do not also scroll or click in the app behind. Everything else on the
keyboard keeps working, and Settings has a switch to turn that off.

## The window

The app opens straight to its main window and everything happens in that one
window: **Settings**, **Help** and **About** open inside it, at the same size,
and the X or **Close** takes you back. There is no second window to lose behind
other apps.

The tray icon (notification area) has the same actions: **Show window**,
**Settings**, **Turn cursor mode on / off** and **Quit**. Double-clicking the
icon opens the window.

Settings are saved to:

| Platform | File |
| --- | --- |
| Windows | `%APPDATA%\CursorisKey\config.json` |
| Linux | `$XDG_CONFIG_HOME/cursoriskey/config.json` (`~/.config` by default) |

`cursoriskey --print-config` prints the exact path and the values in use.

## If something goes wrong

- **The keys do nothing in another app.** Cursor control is probably on: the
  status pill says Running. Press `F8` or `Esc` to stop it. If the whole
  keyboard looks dead, press `Ctrl+Alt+Q` to quit the app; that always works
  because it is read before anything else.
- **The app window is not in front.** Open it from the tray icon
  (**Show window**). It also has a taskbar button, so Alt+Tab and the taskbar
  both reach it.
- **Antivirus flags the download.** One-file Python builds get flagged by some
  scanners. Do not turn your antivirus off: check the file against
  `SHA256SUMS.txt` when the release has one, or build it yourself from source.
  See [docs/ANTIVIRUS.md](docs/ANTIVIRUS.md).
- **The pointer does not move on Linux.** It needs an X11 session. On Wayland
  the app says so at start-up and explains the two options; a pure Wayland
  session cannot move the pointer.
- **A shortcut does nothing.** Pick another one in Settings; combinations the
  app cannot use (more than three keys, a repeated key, the quit shortcut) say
  why instead of failing silently.

## Updates

There is no update system. The app never contacts GitHub, never shows an update
notice and has no update controls. To move to a newer version, download it from
the releases page and replace the file you are running.

## Run it from source

Needs Python 3.10 or newer. This is the developer path; the download above is
the normal way to use the app.

```bash
git clone https://github.com/IGIFI-IT/CursorisKey.git
cd CursorisKey
python -m pip install -r requirements.txt
python -m cursoriskey
```

Command line options:

```bash
cursoriskey --print-config     # show the config file path and settings
cursoriskey --selftest         # run the self check and print JSON
cursoriskey --no-hud           # no on-screen indicator
cursoriskey --no-tray          # no tray icon
cursoriskey --no-window        # no window, hotkeys only
cursoriskey --open-settings    # start on the settings screen
cursoriskey --verbose          # more logging
```

## Building the download files

```bash
python -m pip install pyinstaller
python scripts/build_binary.py
```

The result lands in `dist/`. PyInstaller cannot cross compile, so each build
runs on its own system: the `Build` workflow does that on every `v*` tag, names
each file with the version it was built from (`CursorisKey-win-v0.2.9.1.exe`),
stamps that version into the app, writes the Windows file properties and
publishes `SHA256SUMS.txt`.

The workflow now opens the release as a **draft** with only the versioned files
and `SHA256SUMS.txt` attached, so someone reads it and publishes it by hand
instead of a half-finished release appearing on the releases page.

## How it is tested

```bash
python -m pip install -r requirements-dev.txt
python -m pytest                     # unit tests, no display needed
xvfb-run -a python -m pytest tests/test_ui.py tests/test_ui_regressions.py   # the window tests
bash scripts/e2e_linux.sh            # real pointer, real click, on X11
bash scripts/e2e_suppression.sh      # keys swallowed while the mode is on
python -m cursoriskey --selftest
```

**Tested by running it:** on Linux/X11, the shortcut, arrow-key movement and
acceleration, left and right click, Escape, key suppression, the single window
with its four screens and the slide between them, the settings and their
saving, the shortcut picker with modifiers, the speed slider by dragging, the
start-at-sign-in file, the self check and the end-to-end scripts.

**Built, not tried by hand:** the Windows build. It passes the unit tests and
the smoke check on a Windows runner, but nobody has yet pressed the keys on a
Windows desktop with a real mouse. Please open an issue with what you see.

**Built, not tried by hand:** the macOS build, for the same reason: the tests
and the smoke check ran on the macOS runner for 0.2.9, and the app itself has
not been opened on a Mac.

**Planned:** code signing and notarisation, `.deb` and `.AppImage` packages,
and Wayland support through a portal or `uinput`.
