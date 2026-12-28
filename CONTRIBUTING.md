# Contributing to CursorisKey

Thanks for helping. This is a small app with a short list of rules.

## Setting up

```bash
git clone https://github.com/IGIFI-IT/CursorisKey.git
cd CursorisKey
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
python -m cursoriskey
```

## How the code is laid out

```
src/cursoriskey/
  keys.py             key names and combo parsing (no OS calls)
  hotkey.py           rising-edge matching for the toggle and quit combos
  movement.py         speed maths: base, fine, fast, acceleration
  engine.py           turns held keys into cursor movement on a tick
  session.py          the state machine: keys in, cursor actions out
  backend.py          the mouse interface plus a fake for tests
  config.py           defaults, validation, load and save
  suppress.py         swallowing the keys, per platform
  pynput_mouse.py     the real mouse backend
  pynput_keyboard.py  the global keyboard listener
  ui.py               the control window, the indicator and the settings form
  tray.py             the tray icon
  selftest.py         the self check CI runs on every system
  app.py              wiring, arguments, the tick loop
```

`session.py`, `engine.py`, `movement.py`, `keys.py`, `hotkey.py`, `config.py`
and `suppress.py` never import `pynput` or Tk at import time. Keep it that way: that is what lets the tests run
on a machine with no display.

## Tests

- Add a unit test for any logic you change. `pytest` must pass before a PR.
- If your change touches real cursor movement or key suppression, run
  `bash scripts/e2e_linux.sh` and `bash scripts/e2e_suppression.sh` on Linux,
  and say in the PR which operating systems you tried.
- If your change touches a window, look at it before you open the PR: run the
  app on an X11 display (Xvfb is enough) and take a screenshot.
- Please do not claim a platform works if you have not run it there. Write
  "needs testing" instead; the README keeps a list of what is unverified.

## Pull requests

- One change per pull request, with a short description of what it does and
  how you checked it.
- Match the existing style: standard library only where possible, type hints
  on public functions, no new dependency without a reason in the PR.
- Update the README when you change a setting, a shortcut or the behaviour.

## Reporting a bug

Open an issue with your operating system and version, the Python version, what
you pressed, what you expected and what happened. If the pointer does not move
at all, include the app's output (`python -m cursoriskey --verbose`).
