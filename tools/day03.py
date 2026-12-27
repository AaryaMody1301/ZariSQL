"""Run independent synthetic holdouts and Day 1 format measurements offline."""

import argparse
import json
import platform
import shutil
import subprocess
import sys
from calendar import isleap
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

import PIL
from PIL import Image

from zarisql.contract import FIELDS, WEATHER
from zarisql.weave import render

ROOT = Path(__file__).resolve().parents[1]


def isolated_read(image: Image.Image, *, weighted: bool = False) -> dict:
    """Stage one clean image in a new directory and wait for the reader to exit."""
    with TemporaryDirectory() as directory:
        work = Path(directory)
        package = work / "zarisql"
        package.mkdir()
        for stem in ("contract.py", "pixels.py", "decode.py"):
            shutil.copyfile(ROOT / "zarisql" / stem, package / stem)
        if weighted:
            shutil.copyfile(ROOT / "zarisql" / "weighted.py", package / "weighted.py")
        shutil.copyfile(ROOT / "tools" / "reader_child.py", work / "reader_child.py")
        pillow = Path(Image.__file__).resolve().parent
        for lib in (pillow, pillow.parent / "pillow.libs"):
            if lib.is_dir():
                shutil.copytree(
                    lib,
                    work / lib.name,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                )
        with Image.frombytes("RGB", image.size, image.tobytes()) as clean:
            clean.save(work / "fresh.png", compress_level=6)
        path = (work / "fresh.png").rename(work / "input.png")
        with path.open("rb") as stream:
            result = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-S",
                    "-B",
                    "-X",
                    f"pycache_prefix={work}/empty",
                    "reader_child.py",
                ],
                stdin=stream,
                capture_output=True,
                cwd=work,
                env={},
                close_fds=True,
                timeout=30,
                check=False,
            )
        if result.returncode:
            raise RuntimeError(
                f"reader exited {result.returncode}: {result.stderr.decode()}"
            )
        return json.loads(result.stdout)


def holdout(profile, year, seed):
    """Fresh calendars with random null masks and guaranteed boundary cases."""
    rng = Random(seed)
    rows = []
    for i in range(365 + isleap(year)):
        day = date(year, 1, 1) + timedelta(days=i)
        if profile == WEATHER:
            fields = [rng.randint(-1000, 1000) for _ in range(4)]
            boundary = (-1000, -1, 0, 1000)
        else:
            fields = sorted([rng.randint(0, 4094) for _ in range(3)], reverse=True)
            fields.append(rng.randint(0, 1440))
            boundary = (4094, 4094, 4094, 1440)
        values = tuple(None if rng.randrange(13) == 0 else field for field in fields)
        rows.append((day, values))
    for i, values in enumerate([(0,) * 4, boundary, (None,) * 4]):
        rows[i] = (rows[i][0], values)
    return rows


def expected(profile, year, records):
    """Independent comparison key, grouped directly from the parent records."""
    units = (
        [("°C", 1)] * 4 if profile == WEATHER else [("units", 0)] * 3 + [("minutes", 0)]
    )
    header = {
        "profile": profile,
        "version": 1,
        "year": year,
        "origin": "synthetic",
        "protection": "basic",
        "bits": 12,
        "fields": [
            {"name": name, "unit": unit, "scale": scale}
            for name, (unit, scale) in zip(FIELDS[profile], units, strict=True)
        ],
    }
    rows, evidence = {}, {}
    groups = defaultdict(list)
    for day, values in records:
        rows[day.isoformat()] = list(values)
        evidence[day.isoformat()] = [
            "value" if v is not None else "source_null" for v in values
        ]
        groups["month", day.month].append(values)
        groups["day", day.day].append(values)
    controls = {"month": {}, "day": {}}
    for (axis, index), group in groups.items():
        pairs = []
        for column in zip(*group, strict=True):
            known = [v for v in column if v is not None]
            pairs.append([sum(known), len(known)])
        controls[axis][str(index)] = pairs
    return {
        "status": "ok",
        "header": header,
        "rows": rows,
        "evidence": evidence,
        "controls": controls,
        "issues": [],
    }


def compare(truth, observed) -> int:
    """Count differing leaves and missing or extra entries, preserving JSON types."""
    if type(truth) is not type(observed):
        return 1
    if isinstance(truth, dict):
        return len(truth.keys() ^ observed.keys()) + sum(
            compare(truth[k], observed[k]) for k in truth.keys() & observed.keys()
        )
    if isinstance(truth, list):
        return abs(len(truth) - len(observed)) + sum(
            compare(a, b) for a, b in zip(truth, observed, strict=False)
        )
    return int(truth != observed)


def round_trip(profile, year, records, palette):
    with render(profile, year, records, palette) as panel:
        return isolated_read(panel)


def trials(seed):
    seeds = Random(seed)
    cases = []
    for profile in FIELDS:
        for year in (2024, 2025):
            for i, palette in enumerate(("lagoon", "lac", "lagoon")):
                trial_seed = seeds.getrandbits(64)
                records = holdout(profile, year, trial_seed)
                actual = round_trip(profile, year, records, palette)
                truth = expected(profile, year, records)
                values = [v for _, row in records for v in row]
                case = {
                    "profile": profile,
                    "year": year,
                    "seed": trial_seed,
                    "palette": palette,
                    "rows": len(records),
                    "fields": len(values),
                    "nulls": values.count(None),
                    "zeros": values.count(0),
                    "negatives": sum(v is not None and v < 0 for v in values),
                    "pairs": sum(
                        len(pairs)
                        for axis in truth["controls"].values()
                        for pairs in axis.values()
                    ),
                    "mismatches": compare(truth, actual),
                }
                cases.append(case)
                if i == 0 and year == 2025:
                    # Only January 1 changes. Also check the resulting controls.
                    day, zeros = records[0]
                    j = 1 if profile == WEATHER else 3
                    replacement = (*zeros[:j], 1, *zeros[j + 1 :])
                    edited = [(day, replacement), *records[1:]]
                    changed = round_trip(profile, year, edited, palette)
                    case["changed"] = {
                        "date": day.isoformat(),
                        "field": FIELDS[profile][j],
                        "from": 0,
                        "to": 1,
                        "row_differences": compare(actual["rows"], changed["rows"]),
                        "control_differences": compare(
                            actual["controls"], changed["controls"]
                        ),
                        "mismatches": compare(expected(profile, year, edited), changed),
                    }
    return cases


def main():
    from .measure import measurements

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=310742)
    args = parser.parse_args()
    cases = trials(args.seed)
    changed = [case["changed"] for case in cases if "changed" in case]
    comparisons = measurements()
    mismatches = sum(case["mismatches"] for case in cases + changed)
    mismatches += sum(
        entry["mismatches"] for group in comparisons for entry in group["formats"]
    )
    report = {
        "python": platform.python_version(),
        "pillow": PIL.__version__,
        "system": platform.system(),
        "architecture": platform.machine(),
        "seed": args.seed,
        "holdouts": cases,
        "totals": {
            k: sum(row[k] for row in cases)
            for k in ("rows", "fields", "nulls", "zeros", "negatives", "pairs")
        },
        "measurements": comparisons,
        "mismatches": mismatches,
    }
    print(json.dumps(report, indent=2))
    if mismatches or any(
        (c["row_differences"], c["control_differences"]) != (1, 2) for c in changed
    ):
        raise SystemExit("Day 3 comparison failed")


if __name__ == "__main__":
    main()
