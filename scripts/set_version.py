"""Write the release tag into the package so the app knows its own version.

The Build workflow runs this with the tag it is building (``v0.2.2``), so the
binary reports the same version as the release it came from. Without it the
updater would see the newest release as newer than the running app forever.

Usage: python scripts/set_version.py v0.2.2
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

INIT = Path(__file__).resolve().parent.parent / "src" / "cursoriskey" / "__init__.py"
PATTERN = re.compile(r'^__version__ = "[^"]*"$', re.MULTILINE)


def clean(tag: str) -> str:
    version = str(tag or "").strip().lstrip("vV")
    if not re.fullmatch(r"\d+(\.\d+){0,2}", version):
        raise SystemExit("not a version tag: %r" % tag)
    return version


def write(tag: str, path: Path = INIT) -> str:
    version = clean(tag)
    text = path.read_text(encoding="utf-8")
    if not PATTERN.search(text):
        raise SystemExit("no __version__ line in %s" % path)
    path.write_text(PATTERN.sub('__version__ = "%s"' % version, text, count=1), encoding="utf-8")
    return version


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: set_version.py <tag>")
    print(write(sys.argv[1]))
