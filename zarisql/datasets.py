"""Deterministic, explicitly synthetic examples and strict CSV input."""

import csv
import re
from calendar import isleap
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from random import Random

from .contract import FACTORY, FIELDS, WEATHER, Record

# Invented 09:00 UTC seasonal baselines in tenths of a degree Celsius.
_MONTHLY = (272, 292, 326, 353, 357, 332, 301, 298, 309, 327, 307, 282)
# One intentionally unknown measurement per field, away from the July example.
_NULL_DAYS = {(1, 9): 0, (3, 12): 1, (8, 19): 2, (11, 24): 3}


def generate_records(profile: str, year: int) -> Iterator[Record]:
    """Generate independent profile-years with no network or global random state."""
    if profile not in FIELDS:
        raise ValueError(f"unknown profile {profile!r}")
    rng = Random(2 * year + (profile == FACTORY))
    start = date(year, 1, 1)
    for offset in range(365 + isleap(year)):
        day = start + timedelta(days=offset)
        values: list[int | None]
        if profile == WEATHER:
            reference = _MONTHLY[day.month - 1] + rng.randint(-32, 32)
            values = [reference + rng.randint(-k, k) for k in (12, 26, 45)]
            values.append(reference)
        elif day.weekday() == 6:
            values = [0, 0, 0, 1440]  # Scheduled Sunday shutdown
        else:
            produced = rng.randint(600, 2200)
            inspected = produced - rng.randint(0, 80)
            values = [produced, inspected, rng.randint(0, 36), rng.randint(0, 120)]
        missing = _NULL_DAYS.get((day.month, day.day))
        if missing is not None:
            values[missing] = None
        yield day, tuple(values)


def _integer(text: str) -> int | None:
    if text == "":
        return None
    if not re.fullmatch(r"0|-?[1-9][0-9]*", text):
        raise ValueError(f"expected an integer or empty field, got {text!r}")
    return int(text)


def read_records(path: Path, profile: str) -> Iterator[Record]:
    """Parse typed records. build_grid checks the profile bounds and calendar."""
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        if next(reader, None) != ["date", *FIELDS[profile]]:
            raise ValueError(f"{path}: wrong header for {profile}")
        for row in reader:
            try:
                if len(row) != 5:
                    raise ValueError("expected a date and four measurements")
                day = date.fromisoformat(row[0])
                if row[0] != day.isoformat():
                    raise ValueError("expected YYYY-MM-DD")
                values = tuple(_integer(value) for value in row[1:])
            except ValueError as exc:
                raise ValueError(f"{path}:{reader.line_num}: {exc}") from exc
            yield day, values
