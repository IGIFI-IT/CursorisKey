"""Print a fingerprint of the packaged modules, for the release notes.

Every module that goes into the build is hashed, so a release can say what
went into it without anyone needing a Python version that matches the build.
"""

from __future__ import annotations

import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "cursoriskey"


def module_lines() -> list[str]:
    rows = []
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC).as_posix()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        rows.append("%s %s" % (digest, rel))
    return rows


def main() -> int:
    rows = module_lines()
    if not rows:
        print("no modules found under %s" % SRC, file=sys.stderr)
        return 1
    total = hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()
    version = (ROOT / "src" / "cursoriskey" / "__init__.py").read_text(encoding="utf-8")
    for line in version.splitlines():
        if line.startswith("__version__"):
            print("version %s" % line.split("=", 1)[1].strip().strip('"\''))
            break
    print("packaged modules: %d" % len(rows))
    print("modules fingerprint: %s" % total)
    print()
    print("```")
    for row in rows:
        print(row)
    print("```")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
