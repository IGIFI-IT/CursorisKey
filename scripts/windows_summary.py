"""Print windows-verification.json as a Markdown table for the run page.

The Windows checks write windows-verification.json. That file is uploaded as an
artifact, which needs a signed-in account to download, so the run page shows
the same result here where anyone can read it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "windows-verification.json")
    if not path.exists():
        print("no %s was written" % path.name)
        return 0

    rows = json.loads(path.read_text(encoding="utf-8"))
    if not rows:
        print("no checks ran")
        return 0

    print("| issue | state | check | what it saw |")
    print("| --- | --- | --- | --- |")
    for row in rows:
        detail = str(row.get("detail", "")).replace("|", "/").replace("\n", " ")[:300]
        print("| %s | %s | %s | %s |" % (row.get("issue"), row.get("state"), row.get("check"), detail))

    counts: dict[str, int] = {}
    for row in rows:
        state = str(row.get("state"))
        counts[state] = counts.get(state, 0) + 1

    print()
    print(
        "**%d checks: %d pass, %d fail, %d skipped**"
        % (len(rows), counts.get("PASS", 0), counts.get("FAIL", 0), counts.get("SKIP", 0))
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
