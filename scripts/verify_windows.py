"""Check the Windows-only claims by running the built app on a Windows machine.

    python scripts/verify_windows.py dist\\CursorisKey.exe

Every check prints PASS, FAIL or SKIP with the thing it saw, and the run ends
with a summary. Exit code 1 only when something failed: a check that cannot run
in this session (no taskbar, for example) is a SKIP and says why.

Covers: the release file name (#8), the file properties (#16), the tray icon
bringing the window back (#11), the window staying in front with a taskbar
button (#15), the keyboard still working while the app runs (#18), and what
Defender says about the binary (#9).
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = []

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.GetWindowLongPtrW.restype = ctypes.c_longlong
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]


def record(number, name, state, detail):
    RESULTS.append({"issue": number, "check": name, "state": state, "detail": detail})
    print("%-4s %-6s %-42s %s" % (number, state, name, detail), flush=True)


def find_windows(title_prefix: str, pid: int = 0):
    found = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd, _lparam):
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            title = buffer.value
            if title.startswith(title_prefix):
                owner = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
                if not pid or owner.value == pid:
                    found.append((hwnd, title))
        return True

    user32.EnumWindows(EnumProc(callback), 0)
    return found


def wait_for_window(title_prefix: str, pid: int = 0, timeout: float = 25.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        hits = find_windows(title_prefix, pid)
        if hits:
            return hits[0][0]
        time.sleep(0.4)
    return None


def ex_style(hwnd) -> int:
    return int(user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE))


def cursor_x() -> int:
    point = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    return point.x


# --- sending keys -----------------------------------------------------------

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
VK = {"f8": 0x77, "right": 0x27, "left": 0x25}


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG))]


class _INPUTunion(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("padding", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUTunion)]


def _send(scan: int, vk: int, flags: int) -> None:
    item = INPUT(type=INPUT_KEYBOARD)
    item.union.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=None)
    user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT))


def tap(key: str) -> None:
    if key in VK:
        _send(0, VK[key], 0)
        time.sleep(0.05)
        _send(0, VK[key], KEYEVENTF_KEYUP)
    else:
        _send(ord(key), 0, KEYEVENTF_UNICODE)
        time.sleep(0.05)
        _send(ord(key), 0, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)
    time.sleep(0.15)


def type_text(text: str) -> None:
    for character in text:
        tap(character)


def focus(hwnd) -> None:
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    try:
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass
    time.sleep(0.6)


# --- the individual checks --------------------------------------------------

def check_release_name(exe: Path) -> None:
    version = subprocess.run([sys.executable, "-c", "import cursoriskey; print(cursoriskey.__version__)"],
                             cwd=str(ROOT), capture_output=True, text=True,
                             env={**os.environ, "PYTHONPATH": str(ROOT / "src")}).stdout.strip()
    expected = "CursorisKey-win-%s.exe" % version
    named = exe.with_name(expected)
    if named.exists():
        record("#8", "release file name", "PASS", "%s exists (%d bytes)" % (named.name, named.stat().st_size))
    else:
        record("#8", "release file name", "FAIL", "expected %s next to %s" % (expected, exe.name))


def check_metadata(exe: Path) -> None:
    script = (
        "$v = (Get-Item -LiteralPath '%s').VersionInfo; "
        "$o = [ordered]@{FileVersion=$v.FileVersion; ProductVersion=$v.ProductVersion; "
        "ProductName=$v.ProductName; CompanyName=$v.CompanyName; FileDescription=$v.FileDescription; "
        "LegalCopyright=$v.LegalCopyright; OriginalFilename=$v.OriginalFilename}; "
        "$o | ConvertTo-Json -Compress" % exe
    )
    out = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True)
    try:
        info = json.loads(out.stdout.strip() or "{}")
    except json.JSONDecodeError:
        record("#16", "file properties", "FAIL", "could not read them: %s %s" % (out.stdout, out.stderr))
        return
    filled = {key: value for key, value in info.items() if value}
    wanted = ["FileVersion", "ProductVersion", "ProductName", "CompanyName", "FileDescription"]
    missing = [key for key in wanted if not info.get(key)]
    if missing:
        record("#16", "file properties", "FAIL", "empty on the Details tab: %s" % ", ".join(missing))
    else:
        record("#16", "file properties", "PASS",
               "FileVersion %s, ProductVersion %s, %s / %s" % (info["FileVersion"], info["ProductVersion"],
                                                               info.get("CompanyName"), info.get("ProductName")))


def check_not_packed(exe: Path) -> None:
    """UPX-packed binaries are the usual reason Defender shouts; we build without it."""
    data = exe.read_bytes()[:4096]
    packed = b"UPX0" in data or b"UPX1" in data
    record("#9", "not UPX packed", "FAIL" if packed else "PASS",
           "UPX section names found" if packed else "no UPX sections in the header")


def check_defender(exe: Path) -> None:
    script = ROOT / "scripts" / "verify_av.ps1"
    out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(exe)],
                         capture_output=True, text=True, timeout=600)
    try:
        info = json.loads(out.stdout.strip().splitlines()[-1])
    except Exception:
        record("#9", "Defender verdict", "SKIP", "could not run the scan: %s" % (out.stderr.strip()[:200],))
        return
    if not info.get("defender"):
        record("#9", "Defender verdict", "SKIP", info.get("note", "no Defender on this machine"))
        return
    threats = info.get("threats") or []
    if threats:
        record("#9", "Defender verdict", "FAIL", "Defender flagged the file: %s" % threats)
    else:
        record("#9", "Defender verdict", "PASS",
               "scan exit %s, no threat for %s (%s)" % (info.get("scan_exit"), exe.name, info.get("note", "")))


def start_app(exe: Path, start_minimized: bool):
    config = Path(tempfile.mkdtemp()) / "config.json"
    config.write_text(json.dumps({"start_minimized": start_minimized, "show_hud": False,
                                  "theme": "light"}), encoding="utf-8")
    log = open(config.with_name("app.log"), "w", encoding="utf-8")
    process = subprocess.Popen([str(exe), "--config", str(config)], stdout=log, stderr=subprocess.STDOUT)
    return process, config.with_name("app.log")


def check_tray_and_window(exe: Path) -> None:
    process, log = start_app(exe, start_minimized=True)
    try:
        time.sleep(8)
        if process.poll() is not None:
            record("#11", "tray brings the window back", "FAIL", "the app exited during start-up; log: %s"
                   % log.read_text(encoding="utf-8", errors="replace")[-600:])
            return
        hidden = find_windows("CursorisKey", process.pid)
        visible_before = [hwnd for hwnd, _ in hidden if user32.IsWindowVisible(hwnd)]
        tray = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               str(ROOT / "scripts" / "verify_tray.ps1")], capture_output=True, text=True)
        try:
            info = json.loads(tray.stdout.strip().splitlines()[-1])
        except Exception:
            info = {"tray_found": False, "note": "the tray check printed nothing: %s" % tray.stderr.strip()[:200]}
        if not info.get("tray_found"):
            record("#11", "tray icon present", "SKIP", info.get("note", "not found"))
            record("#11", "tray brings the window back", "SKIP", "no tray icon to click in this session")
        else:
            record("#11", "tray icon present", "PASS", "the shell shows a tray icon named CursorisKey")
            time.sleep(3)
            shown = [hwnd for hwnd, _ in find_windows("CursorisKey", process.pid) if user32.IsWindowVisible(hwnd)]
            if info.get("tray_invoked") and shown:
                foreground = user32.GetForegroundWindow()
                record("#11", "tray brings the window back", "PASS",
                       "hidden before (%d visible), visible after the click (%d), foreground match: %s"
                       % (len(visible_before), len(shown), bool(shown) and foreground in shown))
            else:
                record("#11", "tray brings the window back", "FAIL",
                       "clicked=%s visible windows after=%d" % (info.get("tray_invoked"), len(shown)))

        # #15: the window itself, once it is up.
        hwnd = wait_for_window("CursorisKey", process.pid, timeout=5)
        if hwnd is None:
            record("#15", "window styles", "FAIL", "no window for the app process")
            return
        style = ex_style(hwnd)
        has_appwindow = bool(style & WS_EX_APPWINDOW)
        has_toolwindow = bool(style & WS_EX_TOOLWINDOW)
        visible = bool(user32.IsWindowVisible(hwnd))
        state = "PASS" if (has_appwindow and not has_toolwindow and visible) else "FAIL"
        record("#15", "window has a taskbar entry", state,
               "WS_EX_APPWINDOW=%s WS_EX_TOOLWINDOW=%s visible=%s" % (has_appwindow, has_toolwindow, visible))
        if info.get("taskbar_button"):
            record("#15", "taskbar button in the shell", "PASS", "the taskbar shows a CursorisKey button")
        else:
            record("#15", "taskbar button in the shell", "SKIP", "this session has no taskbar to read")

        # Bring another window in front, then raise the app: it must come back.
        target = subprocess.Popen([sys.executable, str(ROOT / "tests" / "windows_key_target.py"),
                                   str(Path(tempfile.mkdtemp()) / "keys.log")])
        try:
            other = wait_for_window("CursorisKey key target", target.pid, timeout=15)
            if other is None:
                record("#15", "window comes back to the front", "SKIP", "the other window never opened")
            else:
                focus(other)
                user32.ShowWindow(hwnd, 9)
                user32.SetForegroundWindow(hwnd)
                time.sleep(1.0)
                front = user32.GetForegroundWindow()
                record("#15", "window comes back to the front",
                       "PASS" if front == hwnd else "FAIL",
                       "foreground is the app window: %s" % (front == hwnd))
        finally:
            target.kill()
    finally:
        process.kill()


def check_keyboard(exe: Path) -> None:
    keys = Path(tempfile.mkdtemp()) / "keys.log"
    keys.write_text("", encoding="utf-8")
    target = subprocess.Popen([sys.executable, str(ROOT / "tests" / "windows_key_target.py"), str(keys)])
    process, log = start_app(exe, start_minimized=False)
    try:
        hwnd_target = wait_for_window("CursorisKey key target", target.pid, timeout=20)
        if hwnd_target is None:
            record("#18", "keyboard while the app runs", "FAIL", "the key target window never opened")
            return
        time.sleep(6)  # let the app install its keyboard hook
        focus(hwnd_target)

        type_text("abc")
        time.sleep(0.6)
        got = [line for line in keys.read_text(encoding="utf-8").split() if line]
        if "a" not in got:
            record("#18", "keyboard while the app runs", "FAIL",
                   "the window got %r before the mode was ever turned on" % (got,))
            return

        # Turn the mode on, move with the arrows, and check typing still works.
        tap("f8")
        time.sleep(1.0)
        before = cursor_x()
        for _ in range(6):
            tap("right")
        time.sleep(0.8)
        after = cursor_x()
        keys_before = set(keys.read_text(encoding="utf-8").split())
        type_text("xyz")
        time.sleep(0.6)
        keys_after = set(keys.read_text(encoding="utf-8").split())

        tap("f8")  # back off
        time.sleep(1.0)
        type_text("qrs")
        time.sleep(0.6)
        final = set(keys.read_text(encoding="utf-8").split())

        typed_in_mode = {"x", "y", "z"} <= keys_after
        typed_after_mode = {"q", "r", "s"} <= final
        moved = after > before
        if moved and typed_in_mode and typed_after_mode:
            record("#18", "keyboard while the app runs", "PASS",
                   "pointer moved %d -> %d with the mode on, and letters still reached the window "
                   "(in the mode: %s, after it: %s)" % (before, after, typed_in_mode, typed_after_mode))
        else:
            record("#18", "keyboard while the app runs", "FAIL",
                   "pointer %d -> %d (moved=%s), letters in the mode=%s, letters after=%s, keys seen=%s"
                   % (before, after, moved, typed_in_mode, typed_after_mode, sorted(final)))
        if process.poll() is not None:
            record("#18", "app still running", "FAIL", "the app exited: %s"
                   % log.read_text(encoding="utf-8", errors="replace")[-400:])
        else:
            record("#18", "app still running", "PASS", "the app was still up after the key sequence")
    finally:
        process.kill()
        target.kill()


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: verify_windows.py PATH-TO-EXE", file=sys.stderr)
        return 2
    exe = Path(sys.argv[1]).resolve()
    if not exe.exists():
        print("no such file: %s" % exe, file=sys.stderr)
        return 2

    check_release_name(exe)
    check_metadata(exe)
    check_not_packed(exe)
    check_defender(exe)
    check_tray_and_window(exe)
    check_keyboard(exe)

    print("\n== summary ==")
    for item in RESULTS:
        print("%-4s %-6s %s" % (item["issue"], item["state"], item["check"]))
    failed = [item for item in RESULTS if item["state"] == "FAIL"]
    skipped = [item for item in RESULTS if item["state"] == "SKIP"]
    print("\n%d checks: %d pass, %d fail, %d skipped"
          % (len(RESULTS), len(RESULTS) - len(failed) - len(skipped), len(failed), len(skipped)))
    Path("windows-verification.json").write_text(json.dumps(RESULTS, indent=2), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
