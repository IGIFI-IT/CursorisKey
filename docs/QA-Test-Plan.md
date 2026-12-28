# CursorisKey QA Test Plan

## Purpose and scope

This plan prepares final testing for the CursorisKey first-release build. It
covers the main window, cursor control, Settings, Help, About, startup options,
background behavior, themes, and platform-specific behavior.

Only features present in the build under test are in scope. Unsupported,
unimplemented, or unavailable features must be marked **Not available for
testing** instead of treated as passed or failed.

## Build and environment record

Record these values before testing:

| Item | Value |
| --- | --- |
| App version | |
| Build or download name | |
| Build source | Release / CI artifact / source build |
| Operating system and version | |
| Desktop session | X11 / Wayland / Windows desktop / macOS |
| CPU architecture | |
| Display resolution and scale | |
| Keyboard layout and language | |
| Python version | If launching from source |
| Test date | |
| Tester | |

Do not claim support for an operating system unless it has been tested with
the build listed above.

## Available release scope

- Windows: build available; real-hardware behavior must be confirmed.
- Linux: build available for X11. Wayland with XWayland may provide limited
  support; a Wayland session without X11 cannot move the pointer.
- macOS: source code exists, but no downloadable macOS release is expected
  unless a macOS build has been provided.
- Settings: cursor control, startup, and appearance options.
- Help: common workflow questions and About entry point.
- About: app name, creator/company fields, version, dates, and repository link.
- Tray and startup behavior: test only when included by the build and available
  on the test platform.
- Updates: out of scope. The application has no update system or Settings
  Updates section.

## Test data

Use the following values to check shortcut and key behavior:

| Test data | Example |
| --- | --- |
| Valid toggle hotkey | `F8`, `F9`, `Ctrl+F8`, `Alt+K` |
| Valid quit hotkey | `Ctrl+Alt+Q`, `Ctrl+Shift+X` |
| Valid exit key | `Esc`, `Pause` |
| Common shortcut conflict | `Ctrl+C`, `Alt+Tab`, `Ctrl+Alt+Delete` |
| Modifier-only shortcut | `Ctrl`, `Alt`, `Shift` |
| Invalid hotkey value | empty text, modifier-only text, unknown key name |
| Speed values | slider positions 1, 5, and 10 |
| Theme values | System, Light, Dark |
| Accent values | Blue, Green, Purple, Magenta |

Conflicting combinations must be tested against a platform where that shortcut
is known to have an existing OS or application role. Do not report every
pre-existing shortcut conflict as an application defect without reproducing
and documenting the conflict.

## Test cases

### A. Installation and launch

| ID | Steps | Expected result | Status |
| --- | --- | --- | --- |
| A-01 | Launch the packaged application using the platform instructions. | The app starts without a crash and shows the CursorisKey main window. | |
| A-02 | Launch from source with `python -m cursoriskey --verbose`. | The app starts or returns a clear startup error. Startup output identifies config and backend state. | |
| A-03 | Close and relaunch the app normally. | No duplicate tray icon, window, listener, or control mode remains active. | |
| A-04 | Run `python -m cursoriskey --print-config`. | The exact config path and resolved settings are printed. | |
| A-05 | On Linux Wayland without X11, launch the app. | The app stops or clearly explains X11 and XWayland options. | |
| A-06 | On Linux Wayland with X11/XWayland available, launch the app. | The app starts with a clear limitation warning and X11 pointer control remains available where the desktop permits it. | |
| A-07 | On macOS, inspect whether a build is provided and launch it. | If no build is available, mark not available; if available, permissions are requested and any denial is explained. | |

### B. Main window and cursor control

| ID | Steps | Expected result | Status |
| --- | --- | --- | --- |
| B-01 | Open the main window. | It is compact and shows status, Start/Stop, activation shortcut, cursor speed, and arrow-key hint. | |
| B-02 | Press Start. | Status changes to Running and the cursor-control mode becomes active. | |
| B-03 | Press Stop. | Status changes to Stopped and the mode becomes inactive immediately. | |
| B-04 | Press the default `F8` toggle twice. | The first press starts the mode; the second press stops it. | |
| B-05 | Hold Left, Right, Up, and Down individually while active. | The pointer moves in the corresponding direction. | |
| B-06 | Hold two perpendicular arrow keys while active. | Diagonal movement occurs. | |
| B-07 | Release an arrow key. | Pointer movement in that direction stops. | |
| B-08 | Press Esc while active. | The mode exits and normal typing behavior resumes. | |
| B-09 | Press `Space` or `Enter` while active. | The configured left-click action is delivered. | |
| B-10 | Press `Shift+Space` while active. | The configured right-click action is delivered. | |
| B-11 | Activate mode, then switch away to another application. | Configured mode behavior and key swallowing remain consistent with platform capabilities. | |
| B-12 | Stop mode while it was active. | Cursor movement stops and configured keys are restored to normal applications. | |
| B-13 | Set a non-default toggle hotkey in Settings, save, and press it. | The new hotkey starts and stops the mode. | |
| B-14 | Change the cursor speed to position 1, 5, and 10; move with each setting. | Movement speed changes in the expected low/normal/high range. | |
| B-15 | Hold an arrow past the acceleration delay. | Acceleration increases movement according to Settings, up to the configured multiplier. | |
| B-16 | Hold Shift with an arrow and Ctrl with an arrow. | Fine and fast modifiers produce their configured speed ranges. | |
| B-17 | Confirm the app can always be stopped with the UI, configured exit key, toggle hotkey, or quit hotkey. | No tested state leaves cursor control impossible to stop. | |

### C. Settings

| ID | Steps | Expected result | Status |
| --- | --- | --- | --- |
| C-01 | Open Settings from the main window and tray icon. | Both entry points open the same Settings dialog. | |
| C-02 | Change toggle, exit, and quit hotkeys. | Valid values are accepted and reflected in the UI and running behavior. | |
| C-03 | Enter a modifier-only or unknown shortcut. | The app rejects or falls back to a valid default and reports no crash or silent corruption. | |
| C-04 | Set a shortcut that conflicts with the OS or a focused app. | Actual conflict behavior is documented and the app remains usable through the UI. | |
| C-05 | Change cursor speed and fine/fast movement values if exposed. | Saved values control movement and stay consistent after restart. | |
| C-06 | Toggle acceleration, suppression, and HUD options if exposed. | The options change behavior without restarting, or the UI clearly requires restart if implemented. | |
| C-07 | Enable launch-at-login, close, and restart or sign in. | The app follows the platform autostart behavior. Reversal disables startup. | |
| C-08 | Enable start-minimized, close, and relaunch. | The window starts hidden when the tray is available and remains reachable. | |
| C-09 | Choose Light, Dark, and System themes. | The open UI and future launches use the selected appearance. | |
| C-10 | Choose every accent. | The accent is applied consistently in the main window and dialogs. | |
| C-11 | Close Settings with Apply/Cancel or the window control. | Applied values persist; cancelled edits do not persist. | |
| C-12 | Restart the app after saving Settings. | Settings load from the platform config file. | |

### D. Help and About

| ID | Steps | Expected result | Status |
| --- | --- | --- | --- |
| D-01 | Open Help from the main window or tray if available. | Help explains the common workflow and can be closed normally. | |
| D-02 | Open About. | App name, version, company/creator fields, dates, and repository link are shown. | |
| D-03 | Confirm the displayed app version. | It matches the tested build. | |
| D-04 | Open the GitHub repository link. | The repository opens in the configured browser. | |
| D-05 | Open and close secondary dialogs repeatedly. | No crash, orphan window, or layout corruption occurs. | |

### E. Tray, window, and background behavior

| ID | Steps | Expected result | Status |
| --- | --- | --- | --- |
| E-01 | Start the app and use the tray menu to show Settings. | Settings opens and is brought to the foreground. | |
| E-02 | Use the tray toggle to start and stop cursor control. | Status, window, tray icon, and suppression stay synchronized. | |
| E-03 | Use the tray Quit action. | The listener, ticker, UI, and tray stop cleanly. | |
| E-04 | Close the main window while tray is available. | The app hides to the tray rather than unexpectedly quitting. | |
| E-05 | Close the main window while tray is unavailable. | The app quits and does not leave a hidden process. | |
| E-06 | Minimize the app according to platform behavior. | It minimizes or hides consistently and can be restored. | |
| E-07 | Enable start-minimized and use tray/window entry points. | The app remains usable after reaching the UI. | |

### F. Config and error recovery

| ID | Steps | Expected result | Status |
| --- | --- | --- | --- |
| F-01 | Edit the config file, close the app, and relaunch. | Valid values load; invalid values fall back safely and are reported when logging is enabled. | |
| F-02 | Set `toggle_hotkey` to an invalid or modifier-only value. | The app uses the default and does not fail to start. | |
| F-03 | Set `suppress_keys` to false. | Arrow and control keys reach the focused app normally; cursor mode remains usable. | |
| F-04 | Set `show_hud` to false. | The on-screen mode indicator is absent. | |
| F-05 | Corrupt or delete the config file. | The app recreates or safely uses defaults instead of crashing. | |
| F-06 | Remove mouse or keyboard backend availability where possible. | The app reports a clear startup error and exits without freezing. | |
| F-07 | Run `Ctrl+Alt+Q` after changing the quit hotkey. | The app quits only through the current configured quit shortcut and UI quit action. | |

## Platform-specific checks

### Windows

- Verify package launch and SmartScreen behavior.
- Verify low-level keyboard listener and key suppression.
- Verify real pointer movement, clicks, tray icon, and startup behavior.
- Record whether app behavior differs with a virtual machine or remote desktop.

### Linux

- Run the X11 end-to-end scripts from `scripts/e2e_linux.sh` and
  `scripts/e2e_suppression.sh` when the test host has X11.
- Verify Wayland detection and XWayland limitations.
- Record desktop environment and display server.

### macOS

- Mark **Not available for testing** unless a macOS build can be launched.
- If a build is available, verify Accessibility and Input Monitoring prompts,
  pointer movement, key suppression, and login-item behavior.

## Bug reporting

Use `.github/ISSUE_TEMPLATE/bug_report.md`. Every confirmed bug must include:

- App version and build
- Operating system and version
- Steps to reproduce
- Expected result
- Actual result
- Screenshot, recording, or verbose log when useful

Create a separate issue for each reproducible defect. Link the issue to this QA
issue and do not combine unrelated defects.

## Final QA result

Complete one row per test environment:

| Build | Environment | Passed | Failed | Blocked | Not tested |
| --- | --- | ---: | ---: | ---: | ---: |
| | | | | | |

The QA summary must state the exact app version and build, platforms and
desktop sessions tested, and which cases were not tested or blocked. Never
report an untested platform or feature as passed.
