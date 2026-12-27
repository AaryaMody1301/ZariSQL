import csv
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import pytest


def run_cli(command: str, folder: Path):
    return subprocess.run(
        [sys.executable, "-B", "-m", "zarisql", command, str(folder)],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def generated(tmp_path):
    folder = tmp_path / "examples"
    result = run_cli("generate", folder)
    assert result.returncode == 0, result.stderr
    return folder


def test_repeated_runs_produce_identical_bytes_and_measure_each_csv(generated):
    before = {p.name: p.read_bytes() for p in generated.iterdir()}
    result = run_cli("generate", generated)
    assert result.returncode == 0, result.stderr
    assert before == {p.name: p.read_bytes() for p in generated.iterdir()}
    checked = run_cli("validate", generated)
    assert checked.returncode == 0, checked.stderr
    for year, days in [(2024, 366), (2025, 365)]:
        for profile in ("surat_weather", "manufacturing"):
            filename = f"synthetic_{profile}_{year}.csv"
            raw = before[filename]
            assert raw.count(b"\n") == days + 1
            assert b"\r" not in raw
            assert f"{filename}  {days} rows  {len(raw)} bytes" in checked.stdout


def test_checked_in_data_matches_fresh_generation(generated):
    examples = Path(__file__).resolve().parents[1] / "data"
    for path in generated.iterdir():
        assert (examples / path.name).read_bytes() == path.read_bytes(), path.name


def test_every_saved_control_matches_an_independent_csv_grouping(generated):
    with (generated / "synthetic_controls.csv").open() as stream:
        controls = list(csv.DictReader(stream))
    assert len(controls) == 4 * 4 * (12 + 31 + 1)
    # Group the CSV records directly, without constructing the padded grid.
    groups = defaultdict(list)
    for year in (2024, 2025):
        for profile in ("surat_weather", "manufacturing"):
            path = generated / f"synthetic_{profile}_{year}.csv"
            with path.open() as source:
                for row in csv.DictReader(source):
                    day = date.fromisoformat(row.pop("date"))
                    axes = [("month", day.month), ("day", day.day), ("year", 0)]
                    for field, text in row.items():
                        for axis, index in axes:
                            group = groups[profile, year, field, axis, index]
                            if text:
                                group.append(int(text))

    for row in controls:
        key = (
            row["profile"],
            int(row["year"]),
            row["field"],
            row["axis"],
            int(row["index"]),
        )
        values = groups.pop(key)
        assert int(row["sum"]) == sum(values)
        assert int(row["non_null_count"]) == len(values)
    assert not groups


@pytest.mark.parametrize("damage", ["invalid", "missing", "value", "controls"])
def test_validation_fails_without_repairing_files(generated, damage):
    path = generated / "synthetic_surat_weather_2025.csv"
    if damage == "controls":
        path = generated / "synthetic_controls.csv"
        path.write_text(path.read_text().replace("month,1,", "month,9,", 1))
    elif damage == "missing":
        path.unlink()
    else:
        rows = path.read_text().splitlines()
        first = rows[1].split(",")
        first[1] = "1001" if damage == "invalid" else "0"
        rows[1] = ",".join(first)
        path.write_text("\n".join(rows) + "\n")
    before = {p.name: p.read_bytes() for p in generated.iterdir()}
    result = run_cli("validate", generated)
    assert result.returncode != 0
    assert "Traceback" not in result.stderr
    assert "2025" in result.stderr or "controls" in result.stderr
    assert before == {p.name: p.read_bytes() for p in generated.iterdir()}
