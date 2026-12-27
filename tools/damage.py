"""Erase complete tiles before passing a single PNG to the Day 3 reader."""

from datetime import date

from PIL import Image, ImageChops, ImageOps

from zarisql.contract import FACTORY, WEATHER, build_grid
from zarisql.repair import recover_report
from zarisql.weave import render

from .day03 import expected, holdout, isolated_read
from .grids import ROOT, score, source

JULY = {date(2025, 7, d) for d in range(1, 32)}
TARGET = date(2025, 7, 10)
HOLES = [date(2025, m, d) for m in (6, 7) for d in (10, 11)]
ART = ROOT / "artwork"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def box(day):
    x = 128 * day.day
    y = 192 + 128 * (day.month - 1)
    return x, y, x + 128, y + 128


def erase(original, hidden):
    panel = original.copy()
    for day in hidden:
        panel.paste((20, 20, 20), box(day))
    return panel


def _inspect(path):
    with Image.open(path) as saved:
        return isolated_read(saved)


def _witness(report, profile, year, truth, hidden):
    """Check every surviving header, cell, evidence state and control independently."""
    build_grid(profile, year, truth.items())
    key = expected(profile, year, truth.items())
    for day in hidden:
        del key["rows"][day.isoformat()]
        key["evidence"][day.isoformat()] = ["erased"] * 4
    for part in ("header", "rows", "evidence", "controls"):
        require(key[part] == report[part], f"surviving {part} differs from witness")
    require(
        report["status"] == "damaged"
        and sorted((i["at"], i["code"]) for i in report["issues"])
        == sorted((d.isoformat(), "erased") for d in hidden),
        "unexpected damage",
    )


def trace(finding):
    item = {
        "state": finding.state,
        "step": finding.step,
        "controls": [list(k) for k in finding.controls],
    }
    if finding.state in ("direct", "recovered"):
        item["value"] = finding.value
    else:
        item["reason"] = finding.reason
    return item


def _july(out, profile, year):
    hidden = {date(year, 7, d) for d in range(1, 32)}
    name = "surat" if profile == WEATHER else "factory"
    path = out / f"{name}-{year}-july.png"
    if (profile, year) == (FACTORY, 2024):
        # Add a fresh synthetic leap year with source nulls inside July.
        truth = dict(holdout(profile, year, 4704))
        original = render(profile, year, truth.items(), "lac")
    else:
        original = Image.open(ART / f"{name}-{year}.png")
        truth = source(profile, year)
    with original, erase(original, hidden) as panel:
        panel.save(path)
    report = _inspect(path)
    solved = recover_report(report)
    _witness(report, profile, year, truth, hidden)
    result = score(solved, truth, hidden)
    supported = sum(
        f.controls == (("column", day.day),) for day in hidden for f in solved[day]
    )
    require(
        supported == result["recovered"] == 124 and not result["silent_wrong"],
        "July mismatch",
    )
    return {
        "file": path.name,
        "profile": profile,
        "year": year,
        **result,
        "from_columns": supported,
        "example": trace(solved[date(year, 7, 10)][0]),
    }


def _flip(panel, x, y):
    window = x - 3, y - 3, x + 4, y + 4
    panel.paste(ImageOps.mirror(panel.crop(window)), window)


def _broken_borders(panel, truth):
    # Reflect the first stitch of each medallion. The symbol is valid but its CRC fails.
    cases = []
    for day in (10, 11):
        _flip(panel, 192 + 128 * (day - 1) - 18, 1792 - 46)
        report = isolated_read(panel)
        solved = recover_report(report)
        counts = score(solved, truth, JULY)
        failed = [i["at"] for i in report["issues"] if i["code"] == "bad_check"]
        require(
            failed == [f"day/{d}" for d in range(10, day + 1)], "wrong control lost"
        )
        require(
            counts["recovered"] == (124 if day == 10 else 116)
            and counts["unresolved"] == (0 if day == 10 else 8)
            and not counts["silent_wrong"],
            "unsupported repair after control loss",
        )
        cases.append(
            {**counts, "failed_checks": failed, "example": trace(solved[TARGET][0])}
        )
    return cases


def _residual(report, axis, index):
    # Compute what remains for the first field using the damaged report alone.
    total, count = report["controls"][axis][str(index)][0]
    for stamp, values in report["rows"].items():
        if getattr(date.fromisoformat(stamp), axis) == index and values[0] is not None:
            total -= values[0]
            count -= 1
    return [total, count]


def _contradiction(original, truth):
    # Transplant one independently checked day-10 control from a different
    # valid panel. The single missing flower gets two incompatible answers.
    alternate = truth.copy()
    first, *rest = truth[TARGET]
    alternate[TARGET] = (first + 1, *rest)
    region = (1280, 1728, 1408, 1856)
    with (
        erase(original, {TARGET}) as panel,
        render(WEATHER, 2025, alternate.items(), "lagoon") as other,
    ):
        panel.paste(other.crop(region), region)
        report = isolated_read(panel)
    solved = recover_report(report)
    counts = score(solved, truth, {TARGET})
    require(
        counts["inconsistent"] == 1
        and counts["recovered"] == 3
        and not counts["silent_wrong"],
        "conflicting deduction accepted",
    )
    return {
        **counts,
        "deductions": [_residual(report, "month", 7), _residual(report, "day", 10)],
        "example": trace(solved[TARGET][0]),
    }


def _broken_flower(original, truth):
    with original.copy() as panel:
        _flip(panel, 1344, 1024 - 49)
        report = isolated_read(panel)
    solved = recover_report(report)
    counts = score(solved, truth, {TARGET})
    code = report["issues"][0]["code"]
    require(
        code == "bad_check" and counts["unresolved"] == 4, "flower damage misclassified"
    )
    return {**counts, "code": code, "example": trace(solved[TARGET][0])}


def completions():
    base = source(WEATHER, 2025)
    for vector in ((300, 340, 340, 300), (320, 320, 320, 320)):
        records = base.copy()
        for day, value in zip(HOLES, vector, strict=True):
            records[day] = (value, *base[day][1:])
        yield records


def _rectangle(out):
    witnesses = list(completions())
    files = []
    for label, records in zip(("a", "b"), witnesses, strict=True):
        path = out / f"four-{label}.png"
        with (
            render(WEATHER, 2025, records.items(), "lagoon") as original,
            erase(original, HOLES) as damaged,
        ):
            damaged.save(path)
        files.append(path)
    with Image.open(files[0]) as a, Image.open(files[1]) as b:
        identical = (
            a.mode == b.mode == "RGB"
            and a.size == b.size
            and ImageChops.difference(a, b).getbbox() is None
        )
    require(identical, "a surviving pixel distinguishes the completions")
    report = _inspect(files[0])
    solved = recover_report(report)
    for records in witnesses:
        _witness(report, WEATHER, 2025, records, HOLES)
        counts = score(solved, records, HOLES)
        require(counts["unresolved"] == 16, "a completion was guessed")
    rows = [_residual(report, "month", m) for m in (6, 7)]
    columns = [_residual(report, "day", d) for d in (10, 11)]
    require(rows == columns == [[640, 2], [640, 2]], "unexpected residuals")
    total, count = map(sum, zip(*rows, strict=True))
    vectors = [[records[d][0] for d in HOLES] for records in witnesses]
    reached = [any(v >= 340 for v in values) for values in vectors]
    require(reached == [True, False], "witnesses must disagree about 34 C")
    return {
        **counts,
        "files": [p.name for p in files],
        "identical_pixels": identical,
        "all_surviving_constraints": True,
        "completions_tenths": vectors,
        "row_residuals": rows,
        "column_residuals": columns,
        "mean_c": total / (10 * count),
        "reached_34": reached,
    }


def damage_trials(out):
    out.mkdir(exist_ok=True, parents=True)
    july = [_july(out, p, y) for p in (WEATHER, FACTORY) for y in (2024, 2025)]
    truth = source(WEATHER, 2025)
    with Image.open(out / "surat-2025-july.png") as panel:
        one, two = _broken_borders(panel, truth)
    with Image.open(ART / "surat-2025.png") as original:
        contradiction = _contradiction(original, truth)
        damaged = _broken_flower(original, truth)
    return {
        "july": july,
        "one_lost_control": one,
        "two_lost_controls": two,
        "contradiction": contradiction,
        "damaged_flower": damaged,
        "rectangle": _rectangle(out),
    }
