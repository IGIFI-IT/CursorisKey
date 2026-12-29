"""Build a standalone binary with PyInstaller (one per operating system).

    python scripts/build_binary.py

The result lands in dist/: CursorisKey.exe on Windows, CursorisKey.app on
macOS and CursorisKey on Linux. CI runs this on all three runners; run it
yourself on the system you want a build for, because PyInstaller cannot cross
compile.
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    # A one-file build unpacks itself into a temporary folder on every run. That
    # self-extracting bootloader is one of the shapes antivirus heuristics score
    # highest, so a folder build can be asked for with CURSORISKEY_ONEDIR=1.
    one_file = os.environ.get("CURSORISKEY_ONEDIR", "") not in ("1", "true", "yes")
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile" if one_file else "--onedir",
        "--name",
        "CursorisKey",
        "--paths",
        str(ROOT / "src"),
        "--collect-all",
        "pynput",
        "--collect-all",
        "pystray",
        "--noupx",  # packed executables get flagged by antivirus heuristics
    ]
    # The artwork: the executable's own icon and the images the windows show.
    icon = ROOT / "packaging" / "icon.ico"
    if sys.platform in ("win32", "darwin") and icon.exists():
        args.extend(["--icon", str(icon)])
    assets = ROOT / "src" / "cursoriskey" / "assets"
    if assets.is_dir():
        args.extend(["--add-data", "%s%s%s" % (assets, ";" if sys.platform == "win32" else ":", "cursoriskey/assets")])
    if sys.platform in ("win32", "darwin"):
        args.append("--windowed")
    if sys.platform == "win32":
        # File properties on the Details tab, with the version being built.
        from cursoriskey import __version__

        version_file = ROOT / "packaging" / "version_info.txt"
        subprocess.check_call(
            [sys.executable, str(ROOT / "scripts" / "windows_version.py"),
             __version__, str(version_file)]
        )
        args.extend(["--version-file", str(version_file)])
    args.append(str(ROOT / "packaging" / "entry.py"))

    print("running: %s" % " ".join(args))
    subprocess.check_call(args, cwd=str(ROOT))

    if sys.platform == "darwin":
        built = ROOT / "dist" / "CursorisKey.app"
    elif sys.platform == "win32":
        built = ROOT / "dist" / "CursorisKey.exe"
        if not one_file and not built.exists():
            built = ROOT / "dist" / "CursorisKey" / "CursorisKey.exe"
    else:
        built = ROOT / "dist" / "CursorisKey"
        if not one_file and not built.exists():
            built = ROOT / "dist" / "CursorisKey" / "CursorisKey"
    if not built.exists():
        print("the build finished but %s is missing" % built, file=sys.stderr)
        return 1
    print("built %s on %s" % (built, platform.platform()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
