#!/usr/bin/env bash
# Checks that the arrow keys are swallowed while the mode is on, and pass
# through normally when it is off. Needs an X11 display (starts Xvfb if needed).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
APP_PID=""
TARGET_PID=""
XVFB_PID=""
STARTED_XVFB=0

cleanup() {
  for pid in "$APP_PID" "$TARGET_PID"; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then kill "$pid" 2>/dev/null || true; fi
  done
  if [ "$STARTED_XVFB" = "1" ] && [ -n "$XVFB_PID" ]; then kill "$XVFB_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT

if [ -z "${DISPLAY:-}" ] || ! xdotool getmouselocation >/dev/null 2>&1; then
  export DISPLAY=:99
  Xvfb "$DISPLAY" -screen 0 1280x800x24 >/tmp/cursoriskey-xvfb.log 2>&1 &
  XVFB_PID=$!
  STARTED_XVFB=1
  sleep 1.5
fi
echo "display: $DISPLAY"

export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
CONFIG="$(mktemp)"
KEYS="$(mktemp)"
LOG="$(mktemp)"
printf '{ "show_hud": false, "suppress_keys": true }\n' > "$CONFIG"

fail() { echo "FAIL: $*"; echo "--- app log ---"; cat "$LOG"; echo "--- keys seen ---"; cat "$KEYS"; exit 1; }
pointer() { xdotool getmouselocation --shell | awk -F= '/^X=/{x=$2} END{print x}'; }
wait_ready() { for _ in $(seq 1 100); do grep -q "is running" "$LOG" 2>/dev/null && return 0; sleep 0.1; done; return 1; }
wait_for_key() { for _ in $(seq 1 40); do grep -qx "$1" "$KEYS" 2>/dev/null && return 0; sleep 0.05; done; return 1; }

TARGET_LOG="$(mktemp)"
"$PYTHON" "$ROOT/tests/x11_target.py" "$KEYS" >"$TARGET_LOG" 2>&1 &
TARGET_PID=$!
sleep 1.5
TARGET_WIN="$(xdotool search --name 'CursorisKey test target' | head -1)"
[ -n "$TARGET_WIN" ] || { echo "--- target log ---"; cat "$TARGET_LOG"; fail "the test window did not open"; }
xdotool windowfocus "$TARGET_WIN" || true
sleep 0.3

"$PYTHON" -m cursoriskey --config "$CONFIG" --no-hud --no-tray --no-window >"$LOG" 2>&1 &
APP_PID=$!
sleep 1
kill -0 "$APP_PID" 2>/dev/null || fail "the app exited during start-up"
wait_ready || fail "the app never said it was running"
sleep 0.5

xdotool windowfocus "$TARGET_WIN"; sleep 0.2
xdotool key Right
wait_for_key Right || fail "the test window did not receive Right while the mode was off"
echo "mode off: the window received Right"

x0="$(pointer)"
xdotool key ctrl+alt+space; sleep 0.4
xdotool keydown Right; sleep 0.5; xdotool keyup Right; sleep 0.3
x1="$(pointer)"
[ "$x1" -gt "$x0" ] || fail "the pointer did not move while the mode was on ($x0 -> $x1)"
COUNT="$(grep -c '^Right$' "$KEYS" || true)"
[ "$COUNT" -le 1 ] || fail "Right still reached the focused window while the mode was on ($COUNT)"
echo "mode on: the window did not get Right, the pointer moved $x0 -> $x1"

xdotool key Escape; sleep 0.3
BEFORE="$COUNT"
xdotool key Right; sleep 0.5
AFTER="$(grep -c '^Right$' "$KEYS" || true)"
[ "$AFTER" -gt "$BEFORE" ] || fail "Right did not reach the window after leaving the mode"
echo "mode off again: the window received Right"

xdotool key ctrl+alt+q; sleep 0.6
kill -0 "$APP_PID" 2>/dev/null && fail "the quit shortcut did not stop the app"
echo "PASS"
