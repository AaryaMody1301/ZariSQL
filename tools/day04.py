"""Offline recovery experiment. Source records stay in this comparison harness."""

from pathlib import Path

from zarisql.contract import build_grid, controls
from zarisql.datasets import read_records
from zarisql.recovery import Gap
from zarisql.repair import recover_fields

ROOT = Path(__file__).resolve().parents[1]


def source(profile, year):
    path = ROOT / "data" / f"synthetic_{profile}_{year}.csv"
    return dict(read_records(path, profile))


def score(rows, truth, hidden):
    """Compare only after solving. Count withheld fields separately from direct ones."""
    if rows.keys() != truth.keys():
        raise AssertionError("recovery changed calendar addresses")
    counts = {
        "recovered": 0,
        "source_nulls": 0,
        "unresolved": 0,
        "inconsistent": 0,
        "silent_wrong": 0,
    }
    for day, row in rows.items():
        for field, value in zip(row, truth[day], strict=True):
            if day not in hidden:
                if field.state != "direct" or field.value != value:
                    raise AssertionError(f"changed direct field on {day}")
                continue
            counts[field.state] += 1
            if field.state == "recovered":
                counts["source_nulls"] += int(field.value is None)
                counts["silent_wrong"] += int(
                    type(field.value) is not type(value) or field.value != value
                )
                if not field.controls:
                    raise AssertionError("unsupported recovery")
    return counts


def grid_trials(profile, year):
    truth = source(profile, year)
    groups = controls(build_grid(profile, year, truth.items()))
    del groups["year", 0]
    months = [{d for d in truth if d.month == m} for m in range(1, 13)]
    report = {"profile": profile, "year": year}
    for label, masks in [("months", months), ("dates", [{d} for d in truth])]:
        totals = {"trials": len(masks)}
        for hidden in masks:
            cells = {
                d: (Gap.ERASED,) * 4 if d in hidden else row for d, row in truth.items()
            }
            solved = recover_fields(profile, cells, groups)
            for key, count in score(solved, truth, hidden).items():
                totals[key] = totals.get(key, 0) + count
        report[label] = totals
    return report
