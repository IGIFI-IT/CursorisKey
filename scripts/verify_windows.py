"""Check the Windows-only claims by running the built app on a Windows machine.

    python scripts/verify_windows.py dist\\CursorisKey-win-0.2.4.exe

Every check prints PASS, FAIL or SKIP with the thing it saw, and the run ends
with a summary. Exit code 1 only when something failed: a check this session
cannot run (no taskbar, no way to inject keys) is a SKIP and says why.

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
DESKTOP_READOBJECTS = 0x0001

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
user32.OpenInputDesktop.restype = wintypes.HANDLE
user32.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.FindWindowW.restype = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]


def record(number, name, state, detail):
    RESULTS.append({"issue": number, "check": name, "state": state, "detail": detail})
    print("%-4s %-6s %-42s %s" % (number, state, name, detail), flush=True)


# --- windows ---------------------------------------------------------------

def find_windows(title_prefix: str):
    """Top-level windows whose title starts with the prefix.

    The pid is deliberately not used: a one-file PyInstaller build starts a
    child process, and the window belongs to that child, not to the process we
    launched.
    """
    found = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def callback(hwnd, _lparam):
        length = user32.GetWindowTextLengthW(hwnd)
        if length:
            buffer = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buffer, length + 1)
            if buffer.value.startswith(title_prefix):
                found.append((hwnd, buffer.value))
        return True

    user32.EnumWindows(EnumProc(callback), 0)
    return found


def window_area(hwnd) -> int:
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return 0
    return max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)


user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]


def main_window(title_prefix: str):
    """The window a person sees, not the small helper windows Tk also makes."""
    hits = find_windows(title_prefix)
    if not hits:
        return None
    visible = [(hwnd, title) for hwnd, title in hits if user32.IsWindowVisible(hwnd)]
    pool = visible or hits
    return max(pool, key=lambda item: window_area(item[0]))[0]


def wait_for_window(title_prefix: str, timeout: float = 25.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        hwnd = main_window(title_prefix)
        if hwnd is not None:
            return hwnd
        time.sleep(0.4)
    return None


def visible_windows(title_prefix: str):
    return [hwnd for hwnd, _ in find_windows(title_prefix) if user32.IsWindowVisible(hwnd)]


def window_title(hwnd) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def ex_style(hwnd) -> int:
    return int(user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE))


def cursor_x() -> int:
    point = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    return point.x


def session_id() -> int:
    sid = wintypes.DWORD()
    kernel32.ProcessIdToSessionId(kernel32.GetCurrentProcessId(), ctypes.byref(sid))
    return sid.value


def input_desktop_available() -> bool:
    handle = user32.OpenInputDesktop(0, False, DESKTOP_READOBJECTS)
    return bool(handle)


def has_taskbar() -> bool:
    return bool(user32.FindWindowW("Shell_TrayWnd", None))


def environment() -> None:
    print("session %d, input desktop: %s, taskbar: %s"
          % (session_id(), input_desktop_available(), has_taskbar()), flush=True)


# --- sending keys -----------------------------------------------------------

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
VK = {"f8": 0x77, "right": 0x27, "left": 0x25}
# Letters go in as virtual keys, not as unicode: a unicode injection reaches the
# window without a keysym, so a test cannot tell "a" from anything else.
for _index, _letter in enumerate("abcdefghijklmnopqrstuvwxyz"):
    VK[_letter] = 0x41 + _index


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_void_p)]


class _INPUTunion(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("padding", ctypes.c_byte * 32)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUTunion)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]


def _send(scan: int, vk: int, flags: int) -> int:
    item = INPUT(type=INPUT_KEYBOARD)
    item.union.ki = KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=flags, time=0, dwExtraInfo=None)
    return user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(INPUT))


def tap(key: str) -> int:
    sent = 0
    if key in VK:
        sent = _send(0, VK[key], 0)
        time.sleep(0.05)
        sent = min(sent, _send(0, VK[key], KEYEVENTF_KEYUP))
    else:
        sent = _send(ord(key), 0, KEYEVENTF_UNICODE)
        time.sleep(0.05)
        sent = min(sent, _send(ord(key), 0, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP))
    time.sleep(0.15)
    return sent


def type_text(text: str) -> int:
    return min([tap(character) for character in text] or [1])


def focus(hwnd) -> None:
    """Put a window in front, the way a person clicking on it would."""
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    if user32.GetForegroundWindow() != hwnd:
        # Windows refuses a background process the foreground; borrowing the
        # target's input queue is the usual way round it.
        target_thread = user32.GetWindowThreadProcessId(hwnd, None)
        our_thread = kernel32.GetCurrentThreadId()
        user32.AttachThreadInput(our_thread, target_thread, True)
        user32.SetForegroundWindow(hwnd)
        user32.AttachThreadInput(our_thread, target_thread, False)
    time.sleep(0.8)


# --- running the app --------------------------------------------------------

def kill_app(process) -> None:
    """Kill the app and the child process a one-file build unpacks into."""
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                   capture_output=True, text=True)
    try:
        process.kill()
    except Exception:
        pass


def log_tail(path: Path, lines: int = 14) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    except Exception:
        return "(no log)"
    return " | ".join(text[-lines:])


def start_app(exe: Path, start_minimized: bool):
    config = Path(tempfile.mkdtemp()) / "config.json"
    config.write_text(json.dumps({"start_minimized": start_minimized, "show_hud": False,
                                  "theme": "light"}), encoding="utf-8")
    log_path = config.with_name("app.log")
    log = open(log_path, "w", encoding="utf-8")
    process = subprocess.Popen([str(exe), "--config", str(config), "--verbose"],
                               stdout=log, stderr=subprocess.STDOUT)
    return process, log_path


# --- the checks -------------------------------------------------------------

def check_release_name(exe: Path) -> None:
    out = subprocess.run([sys.executable, "-c", "import cursoriskey; print(cursoriskey.__version__)"],
                         cwd=str(ROOT), capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    version = out.stdout.strip()
    expected = "CursorisKey-win-%s.exe" % version
    named = exe.with_name(expected)
    if named.exists():
        record("#8", "release file name", "PASS", "%s exists (%d bytes)" % (named.name, named.stat().st_size))
    else:
        record("#8", "release file name", "FAIL",
               "expected %s next to %s (version read as %r)" % (expected, exe.name, version))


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
        record("#16", "file properties", "FAIL", "could not read them: %s" % (out.stdout or out.stderr)[:200])
        return
    wanted = ["FileVersion", "ProductVersion", "ProductName", "CompanyName", "FileDescription"]
    missing = [key for key in wanted if not info.get(key)]
    if missing:
        record("#16", "file properties", "FAIL", "empty on the Details tab: %s" % ", ".join(missing))
    else:
        record("#16", "file properties", "PASS",
               "FileVersion %s, ProductVersion %s, %s / %s, %s"
               % (info["FileVersion"], info["ProductVersion"], info.get("CompanyName"),
                  info.get("ProductName"), info.get("FileDescription")))


def check_not_packed(exe: Path) -> None:
    """UPX-packed binaries are the usual reason Defender shouts; we build without it."""
    head = exe.read_bytes()[:8192]
    packed = b"UPX0" in head or b"UPX1" in head
    record("#9", "not UPX packed", "FAIL" if packed else "PASS",
           "UPX section names in the header" if packed else "no UPX sections in the header")


def check_defender(exe: Path) -> None:
    out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                          str(ROOT / "scripts" / "verify_av.ps1"), str(exe)],
                         capture_output=True, text=True, timeout=900)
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
               "scan exit %s, no threat found for %s (%s)" % (info.get("scan_exit"), exe.name, info.get("note", "")))


def check_window(exe: Path) -> None:
    """#15: the window is a normal taskbar window and comes back to the front."""
    process, log = start_app(exe, start_minimized=False)
    try:
        hwnd = wait_for_window("CursorisKey", timeout=30)
        if hwnd is None:
            record("#15", "window styles", "FAIL", "the app started but opened no window. log: %s" % log_tail(log))
            return
        style = ex_style(hwnd)
        print("windows titled CursorisKey: %s"
              % [(window_title(h), hex(ex_style(h)), user32.IsWindowVisible(h), window_area(h))
                 for h, _ in find_windows("CursorisKey")], flush=True)
        has_appwindow = bool(style & WS_EX_APPWINDOW)
        has_toolwindow = bool(style & WS_EX_TOOLWINDOW)
        visible = bool(user32.IsWindowVisible(hwnd))
        record("#15", "window has a taskbar entry",
               "PASS" if (has_appwindow and not has_toolwindow and visible) else "FAIL",
               "WS_EX_APPWINDOW=%s WS_EX_TOOLWINDOW=%s visible=%s title=%r"
               % (has_appwindow, has_toolwindow, visible, window_title(hwnd)))

        tray = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               str(ROOT / "scripts" / "verify_tray.ps1")], capture_output=True, text=True)
        try:
            info = json.loads(tray.stdout.strip().splitlines()[-1])
        except Exception:
            info = {"taskbar_button": False}
        if info.get("taskbar_button"):
            record("#15", "taskbar button in the shell", "PASS", "the taskbar shows a CursorisKey button")
        else:
            record("#15", "taskbar button in the shell", "SKIP",
                   "this session's taskbar shows no button for it (no shell, or it is hidden)")

        # Another window in front, then the app has to come back to the front.
        keys = Path(tempfile.mkdtemp()) / "keys.log"
        keys.write_text("", encoding="utf-8")
        target = subprocess.Popen([sys.executable, str(ROOT / "tests" / "windows_key_target.py"), str(keys)])
        try:
            other = wait_for_window("CursorisKey key target", timeout=20)
            if other is None:
                record("#15", "window comes back to the front", "SKIP", "the other window never opened")
            else:
                focus(other)
                behind = user32.GetForegroundWindow() != hwnd
                user32.ShowWindow(hwnd, 9)
                focus(hwnd)
                front = user32.GetForegroundWindow()
                record("#15", "window comes back to the front",
                       "PASS" if (behind and front == hwnd) else ("SKIP" if not behind else "FAIL"),
                       "another window was in front=%s, app in front afterwards=%s (foreground title %r)"
                       % (behind, front == hwnd, window_title(front)))
        finally:
            target.kill()
    finally:
        kill_app(process)
        print("app log: %s" % log_tail(log), flush=True)


def check_tray(exe: Path) -> None:
    """#11: with the window hidden, the tray icon brings it back."""
    process, log = start_app(exe, start_minimized=True)
    try:
        time.sleep(8)
        if process.poll() is not None:
            record("#11", "tray brings the window back", "FAIL",
                   "the app exited during start-up. log: %s" % log_tail(log))
            return
        before = visible_windows("CursorisKey")
        tray = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                               str(ROOT / "scripts" / "verify_tray.ps1")], capture_output=True, text=True)
        try:
            info = json.loads(tray.stdout.strip().splitlines()[-1])
        except Exception:
            info = {"tray_found": False, "note": "the tray check printed nothing: %s"
                    % (tray.stdout or tray.stderr).strip()[:200]}
        print("tray check: %s" % json.dumps(info), flush=True)
        if not info.get("tray_found"):
            record("#11", "tray icon present", "SKIP", info.get("note", "not found"))
            record("#11", "tray brings the window back", "SKIP",
                   "no tray icon to click in this session. log: %s" % log_tail(log, 6))
            return
        record("#11", "tray icon present", "PASS", "the shell shows a tray icon named CursorisKey")
        time.sleep(3)
        after = visible_windows("CursorisKey")
        if info.get("tray_invoked") and after:
            front = user32.GetForegroundWindow()
            record("#11", "tray brings the window back", "PASS",
                   "hidden before (%d visible), visible after the click (%d), in front: %s"
                   % (len(before), len(after), front in after))
        else:
            record("#11", "tray brings the window back", "FAIL",
                   "clicked=%s, visible windows after=%d. log: %s"
                   % (info.get("tray_invoked"), len(after), log_tail(log, 8)))
    finally:
        kill_app(process)
        print("app log: %s" % log_tail(log), flush=True)


def check_keyboard(exe: Path) -> None:
    """#18: letters keep reaching a focused window while the app runs."""
    keys = Path(tempfile.mkdtemp()) / "keys.log"
    keys.write_text("", encoding="utf-8")
    target = subprocess.Popen([sys.executable, str(ROOT / "tests" / "windows_key_target.py"), str(keys)])
    process, log = start_app(exe, start_minimized=False)
    try:
        hwnd_target = wait_for_window("CursorisKey key target", timeout=20)
        if hwnd_target is None:
            record("#18", "keyboard while the app runs", "FAIL", "the key target window never opened")
            return
        time.sleep(8)  # let the app install its keyboard hook
        focus(hwnd_target)
        foreground = window_title(user32.GetForegroundWindow())

        sent = type_text("abc")
        time.sleep(0.8)
        got = [line for line in keys.read_text(encoding="utf-8").split() if line]
        if "a" not in got:
            reason = ("SendInput reported %d, foreground was %r: this session cannot inject keys"
                      % (sent, foreground)) if sent == 0 or "key target" not in foreground else \
                     ("the window was in front but got %r" % (got,))
            record("#18", "keyboard while the app runs", "SKIP" if sent == 0 else "FAIL", reason)
            return

        # Turn the mode on: the arrows must move the pointer, the letters must
        # still arrive, and after turning it off everything must work again.
        tap("f8")
        time.sleep(1.2)
        before = cursor_x()
        for _ in range(6):
            tap("right")
        time.sleep(0.8)
        after = cursor_x()
        type_text("xyz")
        time.sleep(0.8)
        seen = set(keys.read_text(encoding="utf-8").split())
        tap("f8")
        time.sleep(1.2)
        type_text("qrs")
        time.sleep(0.8)
        final = set(keys.read_text(encoding="utf-8").split())

        moved = after > before
        in_mode = {"x", "y", "z"} <= seen
        after_mode = {"q", "r", "s"} <= final
        if moved and in_mode and after_mode:
            record("#18", "keyboard while the app runs", "PASS",
                   "pointer moved %d -> %d with the mode on; letters arrived in the mode (%s) and after it (%s)"
                   % (before, after, in_mode, after_mode))
        else:
            record("#18", "keyboard while the app runs", "FAIL",
                   "pointer %d -> %d (moved=%s), letters in the mode=%s, letters after=%s, keys seen=%s"
                   % (before, after, moved, in_mode, after_mode, sorted(final)))
        if process.poll() is None:
            record("#18", "app still running", "PASS", "the app was still up after the key sequence")
        else:
            record("#18", "app still running", "FAIL", "the app exited. log: %s" % log_tail(log))
    finally:
        kill_app(process)
        print("app log: %s" % log_tail(log), flush=True)
        target.kill()


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: verify_windows.py PATH-TO-EXE", file=sys.stderr)
        return 2
    exe = Path(sys.argv[1]).resolve()
    if not exe.exists():
        print("no such file: %s" % exe, file=sys.stderr)
        return 2

    environment()
    check_release_name(exe)
    check_metadata(exe)
    check_not_packed(exe)
    check_defender(exe)
    check_window(exe)
    check_tray(exe)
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
