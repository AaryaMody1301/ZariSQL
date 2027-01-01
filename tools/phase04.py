"""Offline parent-side recovery comparison. No answers enter the browser."""

import argparse
import json
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

from zarisql.contract import COLUMNS, SERIES
from zarisql.core import Gap
from zarisql.repair import report_evidence, table_evidence
from zarisql.weave import render

from .damage import HOLES, JULY, completions, erase, require
from .day03 import ROOT, expected, isolated_read
from .grids import score
from .phase02 import EXAMPLES, INPUTS, png
from .reinforced import _weighted
from .tabular import parse_csv


def examples():
    for name, truth in zip(("a", "b"), completions(), strict=True):
        yield name, "synthetic-weather", "lagoon", truth
    # Every March day reaches the maximum weighted count-field total.
    # Include both direct and recoverable nulls as well as genuine zeros.
    factory = dict.fromkeys(
        (date(2025, 1, 1) + timedelta(days=i) for i in range(365)),
        (4094, 4094, 4094, 1440),
    )
    for day in (date(2025, 1, 1), date(2025, 6, 10), date(2025, 12, 31)):
        factory[day] = (None, 0, 0, None)
    yield "limits", "synthetic-factory", "lac", factory
    for series, (table, palette) in EXAMPLES.items():
        columns = ["date", *COLUMNS[SERIES[series].profile]]
        raw = (INPUTS / f"tables/{table}.csv").read_bytes()
        yield series, series, palette, dict(parse_csv(columns, raw))


def portable(rows):
    return [
        [
            {
                "row": d.month,
                "column": d.day,
                "state": f.state,
                "value": f.value.value if isinstance(f.value, Gap) else f.value,
                "source_null": f.source_null,
                "step": f.step,
                "controls": f.controls,
                "trace": [
                    [*t.group, *t.ordinary, *(t.weighted or ())] for t in f.trace
                ],
                "reason": f.reason,
            }
            for d, row in rows.items()
            for f in [row[i]]
        ]
        for i in range(4)
    ]


def check(out, name, series, palette, truth, mode):
    profile = SERIES[series].profile
    reinforced = mode == "reinforced"
    controls = expected(profile, 2025, truth.items())["controls"]
    groups = {
        (axis, int(k)): tuple(map(tuple, pairs))
        for axis, block in controls.items()
        for k, pairs in block.items()
    }
    weights = (
        {("month", m): tuple(map(tuple, _weighted(truth, m))) for m in range(1, 13)}
        if reinforced
        else None
    )
    hidden = set(HOLES)
    if name not in ("a", "b"):
        hidden.update(date(2025, 1, d) for d in (1, 2, 3))
        hidden.add(date(2025, 2, 2))
    with render(
        profile, 2025, truth.items(), palette, series=series, reinforced=reinforced
    ) as original:
        data = png(original)
        if name == "a":
            require(
                data == (ROOT / f"web/public/lab/{mode}.png").read_bytes(),
                "public specimen differs",
            )
        trials = [("four" if len(hidden) == 4 else "chain", hidden)]
        if name == "a":
            trials.append(("july", JULY))
        for label, holes in trials:
            key = f"{name}-{mode}-{label}"
            masked = {
                d: (Gap.ERASED,) * 4 if d in holes else v for d, v in truth.items()
            }
            plain = table_evidence(profile, masked, groups, weighted=weights)
            with erase(original, holes) as damaged:
                raster = report_evidence(isolated_read(damaged))
                digest = sha256(damaged.tobytes()).hexdigest()
                damaged.save(out / f"{key}.png")
            require(plain == raster, "different evidence")
            answer = raster.recover()
            require(answer == plain.recover(), "different findings")
            counts = score(answer, truth, holes)
            stalled = 16 if label != "july" and not reinforced else 0
            require(
                counts["silent_wrong"] == 0
                and counts["unresolved"] == stalled
                and counts["recovered"] == len(holes) * 4 - stalled,
                "unexpected result",
            )
            (out / f"{key}.json").write_text(json.dumps(portable(answer)))
            yield dict(
                case=key, original_bytes=len(data), damaged_rgb_sha256=digest, **counts
            )


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    cases = [
        trial
        for example in examples()
        for mode in ("basic", "reinforced")
        for trial in check(out, *example, mode)
    ]
    hashes = {item["case"]: item["damaged_rgb_sha256"] for item in cases}
    for mode in ("basic", "reinforced"):
        require(
            (hashes[f"a-{mode}-four"] == hashes[f"b-{mode}-four"]) == (mode == "basic"),
            "witnesses",
        )
    print(json.dumps(cases, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="disposable comparison directory outside web/",
    )
    build(parser.parse_args().out)
