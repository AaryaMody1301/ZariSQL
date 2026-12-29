"""Recover masked plant dates using only the rows and controls on stdin."""

import json
import sys
from datetime import date
from pathlib import Path


def deny_files(event, args):
    if event == "open":
        raise PermissionError("file access disabled during plant recovery")


def main():
    # -I -S excludes the caller's Python path and site packages.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from zarisql.contract import FACTORY
    from zarisql.core import Gap
    from zarisql.repair import recover_fields

    sys.path.pop(0)
    sys.addaudithook(deny_files)
    rows, blocks = json.load(sys.stdin)
    cells = {
        date.fromisoformat(day): (Gap.ERASED,) * 4 if row is None else tuple(row)
        for day, row in rows.items()
    }
    groups = {(axis, i): tuple(map(tuple, pairs)) for axis, i, pairs in blocks}
    solved = recover_fields(FACTORY, cells, groups)
    evidence = {}
    for day, row in cells.items():
        if row[0] is not Gap.ERASED:
            continue
        fields = solved[day]
        if not all(f.state == "recovered" and f.trace for f in fields):
            raise ValueError("factory erasure did not have a supported solution")
        values = tuple(f.value for f in fields)
        evidence[day.isoformat()] = {
            "recovered": values,
            "residuals": {
                f"{axis}/{n}": [
                    next(t.ordinary for t in f.trace if t.group == (axis, n))
                    for f in fields
                ]
                for axis, n in fields[0].controls
            },
        }
    print(json.dumps(evidence))


if __name__ == "__main__":
    main()
