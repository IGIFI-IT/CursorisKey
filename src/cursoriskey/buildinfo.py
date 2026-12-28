"""The dates the About screen shows, stamped when the build is made.

The design shows Created and Last updated; the app cannot work those out at run
time from a frozen executable, so scripts/set_build_info.py writes them here
from the repository history before a build. When the file has not been stamped
(a run from source), the dates are read from git instead.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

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


def dates() -> Tuple[str, str]:
    """(created, last updated) as the About screen should show them."""
    created, updated = CREATED, LAST_UPDATED
    if not created or not updated:
        git_created, git_updated = _from_git()
        created = created or git_created
        updated = updated or git_updated
    return (created or "—", updated or "—")
