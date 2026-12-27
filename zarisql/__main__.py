"""Generate or validate all four synthetic calendars and their controls."""

import argparse
import csv
from io import StringIO
from pathlib import Path

from .contract import FIELDS, build_grid, controls
from .datasets import generate_records, read_records


def run(directory: Path, generate: bool) -> list[str]:
    if generate:
        directory.mkdir(parents=True, exist_ok=True)
    summary = []
    buffer = StringIO()
    totals = csv.writer(buffer, lineterminator="\n")
    totals.writerow(
        ("profile", "year", "field", "axis", "index", "sum", "non_null_count")
    )

    for profile, fields in FIELDS.items():
        for year in (2024, 2025):
            path = directory / f"synthetic_{profile}_{year}.csv"
            if generate:
                with path.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.writer(stream, lineterminator="\n")
                    writer.writerow(("date", *fields))
                    for day, values in generate_records(profile, year):
                        writer.writerow((day, *values))

            records = list(read_records(path, profile))
            grid = build_grid(profile, year, records)
            for (axis, index), measures in controls(grid).items():
                for field, measure in zip(fields, measures, strict=True):
                    totals.writerow((profile, year, field, axis, index, *measure))
            summary.append(
                f"{path.name}  {len(records)} rows  {path.stat().st_size} bytes"
            )

    path = directory / "synthetic_controls.csv"
    expected = buffer.getvalue().encode("utf-8")
    if generate:
        path.write_bytes(expected)
    elif path.read_bytes() != expected:
        raise ValueError(f"{path}: controls do not match recomputed sums and counts")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("generate", "validate"))
    parser.add_argument("directory", nargs="?", type=Path, default=Path("data"))
    args = parser.parse_args()
    try:
        summary = run(args.directory, args.command == "generate")
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(*summary, sep="\n")


if __name__ == "__main__":
    main()
