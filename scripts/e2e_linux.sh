#!/usr/bin/env bash
# End-to-end check on a real X11 display (or under Xvfb):
#   * the hotkey turns the mode on
#   * holding an arrow key moves the real pointer
#   * Escape stops it
#   * Space sends a real left click
#   * the quit hotkey exits the app
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
APP_PID=""
XVFB_PID=""
STARTED_XVFB=0

cleanup() {
  if [ -n "$APP_PID" ] && kill -0 "$APP_PID" 2>/dev/null; then kill "$APP_PID" 2>/dev/null || true; fi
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
printf '{ "show_hud": false, "tick_hz": 60 }\n' > "$CONFIG"
LOG="$(mktemp)"

pointer() { xdotool getmouselocation --shell | awk -F= '/^X=/{x=$2} /^Y=/{y=$2} END{print x, y}'; }

fail() { echo "FAIL: $*"; echo "--- app log ---"; cat "$LOG"; exit 1; }
wait_ready() { for _ in $(seq 1 100); do grep -q "is running" "$LOG" 2>/dev/null && return 0; sleep 0.1; done; return 1; }

xdotool mousemove 400 400
sleep 0.2
read -r x0 y0 <<<"$(pointer)"
echo "start: $x0,$y0"

"$PYTHON" -m cursoriskey --config "$CONFIG" --no-hud --no-tray >"$LOG" 2>&1 &
APP_PID=$!
sleep 1
kill -0 "$APP_PID" 2>/dev/null || fail "the app exited during start-up"
wait_ready || fail "the app never said it was running"
sleep 0.5

xdotool key F8
sleep 0.3
xdotool keydown Right
sleep 0.6
xdotool keyup Right
sleep 0.1
read -r x1 y1 <<<"$(pointer)"
echo "after holding Right: $x1,$y1"
[ "$y1" = "$y0" ] || fail "the pointer moved vertically ($y0 -> $y1)"
[ $((x1 - x0)) -ge 50 ] || fail "the pointer did not move right (x $x0 -> $x1)"

xdotool key Escape
sleep 0.2
read -r x2 y2 <<<"$(pointer)"
xdotool keydown Right
sleep 0.4
xdotool keyup Right
sleep 0.1
read -r x3 y3 <<<"$(pointer)"
echo "after Escape and holding Right again: $x3,$y3"
[ "$x3" = "$x2" ] || fail "the cursor kept moving after Escape ($x2 -> $x3)"

xdotool key F8
sleep 0.3
# Park the pointer on bare root: a button press is delivered to whatever window
# sits under it, so a stray window would hide the click from the watcher.
xdotool mousemove 640 600
sleep 0.2
CLICK_OK=0
for attempt in 1 2 3; do
  "$PYTHON" "$ROOT/tests/x11_click_watch.py" 5 >/tmp/cursoriskey-click.txt 2>&1 &
  WATCH_PID=$!
  sleep 0.8
  xdotool key space
  sleep 0.6
  if wait "$WATCH_PID"; then
    CLICK_OK=1
    echo "left click seen on attempt $attempt: $(cat /tmp/cursoriskey-click.txt)"
    break
  fi
  echo "attempt $attempt: no click yet, pointer at $(pointer)"
  xdotool key F8
  sleep 0.3
  xdotool key F8
  sleep 0.4
done
[ "$CLICK_OK" = "1" ] || fail "no left click reached the X server"

xdotool key ctrl+alt+q
sleep 0.5
if kill -0 "$APP_PID" 2>/dev/null; then fail "the quit hotkey did not stop the app"; fi
echo "app exited on the quit hotkey"
echo "PASS"
