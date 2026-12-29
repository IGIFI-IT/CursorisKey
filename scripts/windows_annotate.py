"""Turn the failed Windows checks into annotations a public reader can see.

The job log needs a signed-in account to download, and the run page's summary
needs scrolling, but check-run annotations are readable for a public
repository. So each FAIL becomes one annotation naming the check and what it
saw.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "windows-verification.json")
    if not path.exists():
        print("::error title=windows checks::no windows-verification.json was written")
        return 1

    rows = json.loads(path.read_text(encoding="utf-8"))
    failures = [row for row in rows if str(row.get("state")) == "FAIL"]
    for row in failures:
        detail = str(row.get("detail", "")).replace("\n", " ")[:400]
        print("::error title=%s %s::%s" % (row.get("issue"), row.get("check"), detail))

    if not failures:
        print("no FAIL rows")
        return 0

    print("%d of %d checks failed" % (len(failures), len(rows)))
    return 1


if __name__ == "__main__":
    sys.exit(main())
