"""Stamp the About screen's dates into the package before a build.

    python scripts/set_build_info.py

Reads the repository history and rewrites src/cursoriskey/buildinfo.py, so the
built app can show when the project started and when this build was made. CI
runs it right before PyInstaller; without it the app falls back to git.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "src" / "cursoriskey" / "buildinfo.py"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True, text=True).stdout.strip()


def main() -> int:
    created = git("log", "--reverse", "--format=%cs")
    created = created.split()[0] if created else ""
    updated = git("log", "-1", "--format=%cs")
    if not created or not updated:
        print("no git history to read", file=sys.stderr)
        return 1

    text = TARGET.read_text(encoding="utf-8")
    lines = []
    for line in text.splitlines():
        if line.startswith("CREATED = "):
            line = 'CREATED = "%s"' % created
        elif line.startswith("LAST_UPDATED = "):
            line = 'LAST_UPDATED = "%s"' % updated
        lines.append(line)
    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("created %s, last updated %s" % (created, updated))
    return 0


if __name__ == "__main__":
    sys.exit(main())
