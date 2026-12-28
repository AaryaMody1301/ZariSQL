"""Replay the synthetic pilot offline and emit JSON, or show the short SQL demo."""

import argparse
import csv
import json
import platform
from datetime import date
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

import PIL
from PIL import Image

from zarisql.__main__ import run as validate
from zarisql.contract import FACTORY, FIELDS
from zarisql.queries import open_panel

from .damage import ART, HOLES, TARGET, _witness, erase, require
from .day03 import isolated_read, trials
from .day04 import run as day04
from .grids import ROOT
from .measure import measurements


def examples():
    """Create each damaged input before reading it. No CSVs or answer keys."""
    answers = {}
    july, four = "day04/surat-2025-july.png", "day04/four-a.png"
    with (
        Image.open(ART / july) as image,
        open_panel(isolated_read(image), f"artwork/{july}") as q,
    ):
        engine = q.engine
        answers["direct"] = q.forecast(1, 1)
        answers["null"] = q.forecast(1, 9)
        answers["recovered"] = q.forecast(7, 10)
    with (
        Image.open(ART / four) as image,
        open_panel(isolated_read(image), f"artwork/{four}") as q,
    ):
        answers.update(q.four_holes())

    # The donor has the same header and a different, checked column 10.
    # The erased July 10 can no longer satisfy both it and the July border.
    region = (1280, 1728, 1408, 1856)
    with (
        Image.open(ART / "surat-2025.png") as original,
        erase(original, {TARGET}) as panel,
        Image.open(ART / four) as donor,
    ):
        panel.paste(donor.crop(region), region)
        conflict = isolated_read(panel)
    with open_panel(
        conflict, f"artwork/surat-2025.png minus July 10, day/10 from artwork/{four}"
    ) as q:
        answers["contradiction"] = q.forecast(7, 10)

    factory = "factory-2025.png"
    damaged = f"artwork/{factory} minus June 10–11 and July 10–11"
    with Image.open(ART / factory) as original, erase(original, HOLES) as image:
        masked = isolated_read(image)
        with open_panel(masked, damaged) as q:
            answers["masked_month"] = q.reject_rate(7)
            answers["masked_day"] = q.reject_rate(7, 10)
            answers["shift"] = q.reject_rate(7, 10, shift="night")
        image.paste((20, 20, 20), (4096, 960, 4224, 1088))
        image.paste((20, 20, 20), region)
        with open_panel(
            isolated_read(image), f"{damaged}, lost month/7 and day/10"
        ) as q:
            answers["lost_controls"] = q.reject_rate(7)
        with open_panel(isolated_read(original), f"artwork/{factory}") as q:
            answers["intact_month"] = q.reject_rate(7)
            answers["zero"] = q.reject_rate(1, 5)
            answers["null_inspected"] = q.reject_rate(3)
            answers["null_rejected"] = q.reject_rate(8)
    return engine, answers, masked


def compare_factory(answers, masked):
    """After SQL closes, independently pair and sum the withheld CSV records."""
    with (ROOT / "data/synthetic_manufacturing_2025.csv").open(newline="") as stream:
        truth = {
            date.fromisoformat(row["date"]): tuple(
                int(row[name]) if row[name] else None for name in FIELDS[FACTORY]
            )
            for row in csv.DictReader(stream)
        }
    checks = {}
    for key, month, day in (
        ("intact_month", 7, None),
        ("masked_month", 7, None),
        ("zero", 1, 5),
        ("null_inspected", 3, None),
        ("null_rejected", 8, None),
    ):
        pairs = [
            (i, r)
            for d, (_, i, r, _) in truth.items()
            if d.month == month
            and (day is None or d.day == day)
            and i is not None
            and r is not None
        ]
        numerator = sum(r for i, r in pairs)
        denominator = sum(i for i, r in pairs)
        expected = str(Fraction(numerator, denominator)) if denominator else None
        actual = answers[key]
        require(
            actual["coverage"]["eligible"] == len(pairs)
            and actual["numerator"] == numerator
            and actual["denominator"] == denominator
            and actual["result"] == expected
            and actual["status"] == ("VERIFIED" if denominator else "UNKNOWN"),
            f"{key} differs from independent paired counts",
        )
        checks[key] = [len(pairs), numerator, denominator]

    require(
        answers["masked_day"]["status"]
        == answers["lost_controls"]["status"]
        == "UNKNOWN"
        and answers["shift"]["status"] == "UNSUPPORTED",
        "unjustified factory claim",
    )

    # Moving one rejection around the rectangle changes the day but leaves
    # every observed flower and pair intact. Neither table enters SQL.
    other = truth.copy()
    for d, delta in zip(HOLES, (1, -1, -1, 1), strict=True):
        p, i, r, minutes = truth[d]
        other[d] = (p, i, r + delta, minutes)
    for records in (truth, other):
        _witness(masked, FACTORY, 2025, records, HOLES)
    return {
        "eligible_rejected_inspected": checks,
        "possible_july_10_counts": [
            {"inspected": r[TARGET][1], "rejected": r[TARGET][2]}
            for r in (truth, other)
        ],
    }


def replay():
    """Repeat the calendar, blind and recovery checks in a temporary directory."""
    validate(ROOT / "data", generate=False)
    holdouts = trials(310742)
    edits = [case["changed"] for case in holdouts if "changed" in case]
    require(
        not any(case["mismatches"] for case in holdouts + edits)
        and len(holdouts) == 12
        and len(edits) == 2
        and all(
            (e["row_differences"], e["control_differences"]) == (1, 2) for e in edits
        ),
        "blind comparison failed",
    )
    with TemporaryDirectory() as folder:
        prior = day04(Path(folder))
        samples = list(Path(folder).glob("*.png"))
        require(len(samples) == 8, "missing Day 4 sample")
        for sample in samples:
            with (
                Image.open(ART / "day04" / sample.name) as saved,
                Image.open(sample) as new,
            ):
                require(
                    saved.tobytes() == new.tobytes(), f"pixels changed in {sample.name}"
                )
    grids, basic = prior["grids"], prior["basic"]
    return {
        "blind_seed": 310742,
        "blind_calendars": len(holdouts),
        "one_field_edits": len(edits),
        "matched_day04_panels": len(samples),
        "blind_fields": sum(r["fields"] for r in holdouts),
        "blind_control_pairs": sum(r["pairs"] for r in holdouts),
        "blind_mismatches": sum(r["mismatches"] for r in holdouts),
        "without_png": {
            key: {
                metric: sum(g[key][metric] for g in grids) for metric in grids[0][key]
            }
            for key in ("months", "dates")
        },
        "july_fields_recovered": sum(case["recovered"] for case in basic["july"]),
        "identical_pixels": basic["rectangle"]["identical_pixels"],
    }


def show(answers, engine):
    """A short, readable view of the same results as the JSON report."""
    print(f"ZariSQL · synthetic 2025 calendars · {engine}")
    labels = {
        "direct": "Jan 1, direct",
        "null": "Jan 9, source null",
        "recovered": "Jul 10, all July erased",
        "mean": "Four erased forecasts, mean",
        "bounds": "Jun 10, possible range",
        "threshold": "Any of the four ≥ 34 °C?",
        "contradiction": "Jul 10, conflicting border",
        "intact_month": "July, intact",
        "masked_month": "July, two dates erased",
        "masked_day": "Jul 10, erased",
        "shift": "Jul 10, night shift",
        "lost_controls": "July, two controls lost",
        "zero": "Jan 5, shutdown",
        "null_inspected": "March, missing inspection",
        "null_rejected": "August, missing rejection",
    }
    for key, label in labels.items():
        if key == "direct":
            print("\nSurat · 24-hour forecast in °C")
        if key == "intact_month":
            print("\nFactory · rejected / inspected on the same dates")
        answer = answers[key]
        value = answer["result"]
        if value is None:
            value = answer.get("reason") or next(
                iter(answer.get("conflicts", {}).values()), "—"
            )
        elif "display" in answer:
            value = (
                f"{answer['numerator']}/{answer['denominator']} = {answer['display']}"
            )
        elif isinstance(value, list):
            value = f"{' to '.join(value)}  ({answer['feasible']:,} possibilities)"
        print(f"  {label:29} {answer['status']:12} {value}")
        for w in answer.get("witnesses", []):
            temps = [format(Fraction(x, 10), ".1f") for x in w["values_tenths"]]
            print(
                f"    {'Yes' if w['reached'] else 'No ':3}  {', '.join(temps)}  (Jun 10–11, Jul 10–11)"
            )
    print("\nPaired totals matched the independent CSV calculation.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--demo",
        action="store_true",
        help="just the fresh SQL examples and factory check",
    )
    args = parser.parse_args()
    engine, answers, masked = examples()
    comparison = compare_factory(answers, masked)
    if args.demo:
        show(answers, engine)
        return
    prior = replay()
    sizes = measurements(measure_borders=True)
    require(
        not any(f["mismatches"] for case in sizes for f in case["formats"]),
        "storage comparison lost records",
    )
    report = {
        "synthetic": True,
        "sql": engine,
        "python": platform.python_version(),
        "pillow": PIL.__version__,
        "system": platform.system(),
        "architecture": platform.machine(),
        "answers": answers,
        "withheld_factory": comparison,
        "replay": prior,
        "timing": "In memory, perf_counter_ns, median milliseconds after one warm-up.",
        "measurements": sizes,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
