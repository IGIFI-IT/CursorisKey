"""The dates the About screen shows, stamped when the build is made.

The design shows Created and Last updated; the app cannot work those out at run
time from a frozen executable, so scripts/set_build_info.py writes them here
from the repository history before a build. When the file has not been stamped
(a run from source), the dates are read from git instead.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Tuple

REPOSITORY = "https://github.com/IGIFI-IT/CursorisKey"

CREATED = ""
LAST_UPDATED = ""


def _from_git() -> Tuple[str, str]:
    """First and last commit dates, for a run from the source tree."""
    import subprocess

    root = Path(__file__).resolve().parents[2]
    try:
        first = subprocess.run(["git", "log", "--reverse", "--format=%cs"], cwd=str(root),
                               capture_output=True, text=True, timeout=5).stdout.split()
        last = subprocess.run(["git", "log", "-1", "--format=%cs"], cwd=str(root),
                              capture_output=True, text=True, timeout=5).stdout.strip()
        return (first[0] if first else "", last)
    except Exception:
        return ("", "")


_CACHE: Optional[Tuple[str, str]] = None


def dates() -> Tuple[str, str]:
    """(created, last updated) as the About screen should show them.

    The answer is worked out once and kept: the About screen is opened while
    the user waits, and running git there made it take seconds. A frozen build
    never runs git at all, because the executable has no repository beside it
    and the dates are stamped in at build time.
    """
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    created, updated = CREATED, LAST_UPDATED
    if (not created or not updated) and not getattr(sys, "frozen", False):
        git_created, git_updated = _from_git()
        created = created or git_created
        updated = updated or git_updated
    _CACHE = (created or "—", updated or "—")
    return _CACHE
