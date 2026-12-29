"""End-to-end offline replay, separate file readers and masked factory checks."""

import csv
import gzip
import json
import socket
import subprocess
import sys
from datetime import date
from decimal import Decimal
from hashlib import sha256

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from tools import phase01, plants
from tools.input_metrics import factory_metrics
from zarisql.contract import FACTORY, WEATHER, build_grid

SNAPSHOT = phase01.DATA / "snapshots/surat-2025.json.gz"
SAVED = phase01.DATA / "phase01"


def read_table(name):
    with (SAVED / f"tables/{name}.csv").open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        columns = next(reader)
        rows = [
            (date.fromisoformat(day), tuple(int(v) if v else None for v in row))
            for day, *row in reader
        ]
    assert len(rows) == 365 and rows == sorted(rows)
    table = pq.ParquetFile(SAVED / f"tables/{name}.parquet").read(use_threads=False)
    assert table.column_names == columns
    assert table.schema.types == [pa.date32()] + [pa.int16()] * 4
    assert rows == [
        (d, tuple(row))
        for d, *row in zip(*(c.to_pylist() for c in table.columns), strict=True)
    ]
    return rows


def test_snapshot_target_values_against_both_exports_by_key():
    rows = read_table("surat_gfs_era5_2025")
    build_grid(WEATHER, 2025, rows)
    # Read the raw snapshot without using the pipeline's parser or calendar.
    targets = {}
    with gzip.open(SNAPSHOT) as f:
        items = json.load(f, parse_float=Decimal)
    for item in items:
        hourly = item["response"]["hourly"]
        for i, stamp in enumerate(hourly["time"]):
            if stamp.endswith("T09:00"):
                for key in hourly.keys() - {"time"}:
                    assert (stamp, key) not in targets
                    targets[stamp, key] = hourly[key][i]
    fields = [f"temperature_2m_previous_day{d}" for d in (1, 3, 7)] + ["temperature_2m"]
    assert len(targets) == 365 * 4
    for day, row in rows:
        assert row == tuple(targets[f"{day}T09:00", f] * 10 for f in fields)
    assert [sum(c) for c in zip(*dict(rows).values(), strict=True)] == [
        114952,
        114254,
        114334,
        108645,
    ]


def test_incomplete_snapshot_preserves_the_calendar_and_reports_real_overlap(tmp_path):
    with gzip.open(SNAPSHOT) as f:
        items = json.load(f)
    gfs, era5 = (item["response"]["hourly"] for item in items[:2])
    i = gfs["time"].index("2025-01-01T09:00")
    gfs["temperature_2m_previous_day1"][i] = 0
    gfs["temperature_2m_previous_day3"][i] = None
    j = era5["time"].index("2025-01-02T09:00")
    for column in era5.values():
        column.pop(j)
    snapshot = tmp_path / "gaps.gz"
    snapshot.write_bytes(gzip.compress(json.dumps(items[::-1]).encode()))
    files = phase01.build(snapshot)
    name = "surat_gfs_era5_2025"
    rows = list(csv.reader(files[f"tables/{name}.csv"].decode().splitlines()))
    assert len(rows) == 366  # Header plus every real day.
    assert rows[1][:3] == ["2025-01-01", "0", ""]
    assert rows[2][-1] == ""
    coverage = json.loads(files["reports/coverage.json"])[name]
    assert coverage["missing_date_field_reason"] == [
        ["2025-01-01", "forecast_72h", "source_null"],
        ["2025-01-02", "reference", "missing_target_hour"],
    ]
    assert coverage["paired_days_by_lead_hours"] == {"24": 364, "72": 363, "168": 364}
    assert coverage["common_days"] == 363
    metrics = csv.DictReader(files["reports/weather_metrics.csv"].decode().splitlines())
    assert [int(m["pairs"]) for m in metrics if m["period"] == "year"] == [
        363,
        363,
        363,
        364,
        363,
        364,
    ]


def test_factory_two_patterns_equal_totals_and_incomplete_march():
    a, b = (read_table(f"synthetic_factory_{name}_2025") for name in "ab")
    assert [v[2] for _, v in a[:2]] == [10, 0]
    assert [v[2] for _, v in b[:2]] == [1, 9]
    for records in (a, b):
        build_grid(FACTORY, 2025, records)
        columns = list(zip(*dict(records).values(), strict=True))
        assert [sum(n for n in col if n is not None) for col in columns] == [
            396832,
            382800,
            3840,
            60553,
        ]
        assert all(col.count(None) == 1 for col in columns)
        year, jan, feb, mar, *_ = factory_metrics(records)
        assert jan["matched_days"] == 31 and jan["positive_inspection_days"] == 30
        assert jan["matched_inspected"] == 29000 and jan["matched_rejected"] == 290
        assert jan["full_rate_pct"] == 1
        assert jan["unweighted_daily_mean_pct"] == (1.2667 if records is a else 1)
        assert feb["matched_inspected"] == 0 and feb["full_rate_pct"] is None
        assert mar["matched_days"] == 29 and mar["full_rate_pct"] is None
        assert (mar["matched_rejected"], mar["matched_inspected"]) == (344, 34400)
        assert (year["matched_rejected"], year["matched_inspected"]) == (3821, 382100)
        assert year["matched_days"] == 363 and year["full_rate_pct"] is None
    for left, right in zip(factory_metrics(a), factory_metrics(b), strict=True):
        for key in (
            "matched_days",
            "matched_inspected",
            "matched_rejected",
            "full_rate_pct",
        ):
            assert left[key] == right[key]


def test_erasure_repair_boundary_only_gets_masked_values_and_retained_groups(
    monkeypatch,
    tmp_path,
):
    records = read_table("synthetic_factory_a_2025")
    original_run = subprocess.run
    calls = []

    def checked(command, **kwargs):
        assert command[1:4] == ["-I", "-S", "-B"]
        assert command[4].endswith("plant_worker.py")
        assert len(command) == 5
        rows, groups = json.loads(kwargs["input"])
        assert rows == {
            str(day): None
            if day in (date(2025, 1, 2), date(2025, 3, 15))
            else list(row)
            for day, row in records
        }
        assert len(groups) == 43
        assert {tuple(group[:2]) for group in groups} == {
            (axis, i)
            for axis, count in (("month", 12), ("day", 31))
            for i in range(1, count + 1)
        }
        calls.append(command)
        # Repeat the same deductions in a fresh interpreter. Import the
        # adapter first, then block file opens before receiving any evidence.
        program = """
import json, sys
from datetime import date
sys.path.insert(0, sys.argv[1])
from zarisql.core import Gap
from zarisql.repair import recover_fields
assert "tools.plants" not in sys.modules
def deny(event, args):
    if event == "open":
        raise AssertionError(args)
sys.addaudithook(deny)
rows, groups = json.load(sys.stdin)
masked = {date.fromisoformat(day): tuple(row) if row else (Gap.ERASED,) * 4
          for day, row in rows.items()}
controls = {(axis, i): tuple(map(tuple, pairs)) for axis, i, pairs in groups}
answers = recover_fields("manufacturing", masked, controls)
print(json.dumps({str(d): [f.value for f in row] for d, row in answers.items()
                  if masked[d][0] is Gap.ERASED}))
"""
        run = original_run(
            [sys.executable, "-I", "-S", "-B", "-c", program, str(phase01.DATA.parent)],
            cwd=tmp_path,
            input=kwargs["input"],
            text=True,
            capture_output=True,
            check=True,
            timeout=15,
        )
        solved = original_run(command, **kwargs)
        assert solved.returncode == 0, solved.stderr
        assert json.loads(run.stdout) == {
            day: proof["recovered"] for day, proof in json.loads(solved.stdout).items()
        }
        return solved

    monkeypatch.setattr(subprocess, "run", checked)
    proof = plants.erasure_demo(records)
    assert len(calls) == 1
    assert proof["2025-01-02"]["recovered"] == (950, 900, 0, 33)
    assert proof["2025-03-15"]["recovered"] == (1970, None, 19, 25)
    assert proof["2025-03-15"]["residuals"]["column/15"][1] == (0, 0)


def test_recovery_worker_cannot_read_generator_provenance(tmp_path):
    # Probe the actual worker at the solver boundary in a disposable interpreter.
    program = """
import sys
from datetime import date
sys.path.insert(0, sys.argv[1])
from tools import plant_worker
from zarisql import repair
from zarisql.core import Gap
def probe(profile, cells, groups):
    assert profile == "manufacturing"
    assert cells[date(2025, 1, 2)] == (Gap.ERASED,) * 4
    assert "tools.plants" not in sys.modules and "tools.phase01" not in sys.modules
    try:
        open(sys.argv[2], "rb").close()
    except PermissionError:
        sys.exit(0)
    raise AssertionError("worker opened provenance")
repair.recover_fields = probe
plant_worker.main()
raise AssertionError("probe did not run")
"""
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "-B",
            "-c",
            program,
            str(phase01.DATA.parent),
            str(phase01.RECIPE),
        ],
        input='[{"2025-01-02": null}, []]',
        text=True,
        cwd=tmp_path,
        check=True,
        timeout=15,
    )


@pytest.mark.parametrize("profile", [WEATHER, FACTORY])
def test_export_rejects_duplicate_days_and_invalid_business_values(profile):
    name = "synthetic_factory_b_2025" if profile == FACTORY else "surat_gfs_era5_2025"
    records = read_table(name)
    with pytest.raises(ValueError, match="duplicate"):
        phase01._export({}, profile, name, records + [records[0]])
    bad = (5, 8, 3, 0) if profile == FACTORY else (-1001, 0, 0, 0)
    records[0] = (records[0][0], bad)
    with pytest.raises(ValueError, match="expected produced|must be an integer"):
        phase01._export({}, profile, name, records)


def test_byte_identical_offline_rebuild_and_explicit_demo(tmp_path, monkeypatch):
    monkeypatch.setattr(
        socket, "socket", lambda *a, **kw: pytest.fail("network during replay")
    )
    files = phase01.build(SNAPSHOT)
    assert files == {
        p.relative_to(SAVED).as_posix(): p.read_bytes()
        for p in SAVED.rglob("*")
        if p.is_file()
    }
    manifest = json.loads(files["manifest.json"])
    assert (
        sha256(SNAPSHOT.read_bytes()).hexdigest()
        == manifest["weather"]["snapshot_sha256"]
    )
    for path, digest in manifest["sha256"].items():
        assert sha256(files[path]).hexdigest() == digest
    out = tmp_path / "collection"
    phase01.publish(files, out)
    phase01.publish(phase01.build(SNAPSHOT), out)
    demo = phase01.build(None)
    manifest = json.loads(demo["manifest.json"])
    assert manifest["weather"]["origin"] == "synthetic"
    assert manifest["weather"]["real_coverage"] == "pending"
    pilot = phase01.DATA / manifest["weather"]["source"]
    assert manifest["weather"]["sha256"] == sha256(pilot.read_bytes()).hexdigest()
    assert b"synthetic_surat_2025" in demo["reports/weather_metrics.csv"]
    info = json.loads(demo["reports/coverage.json"])["synthetic_surat_2025"]
    assert info["common_days"] == 361 and len(info["missing_date_field_reason"]) == 4
    assert set(info["paired_days_by_lead_hours"].values()) == {363}
    with pytest.raises(ValueError, match="different output"):
        phase01.publish(demo, out)
    assert (out / "manifest.json").read_bytes() == files["manifest.json"]
    with pytest.raises(FileNotFoundError):
        phase01.build(tmp_path / "absent.gz")


def test_manifest_hashes_the_inputs_used_even_if_replaced(tmp_path, monkeypatch):
    snapshot = tmp_path / SNAPSHOT.name
    original_recipe = phase01.RECIPE
    recipe = tmp_path / original_recipe.name
    snapshot.write_bytes(SNAPSHOT.read_bytes())
    recipe.write_bytes(original_recipe.read_bytes())
    monkeypatch.setattr(phase01, "RECIPE", recipe)
    load_snapshot, generate = phase01.load_snapshot, phase01.generate

    # Simulate refreshes after parsing each source, before publishing the manifest.
    def refresh_weather(source):
        result = load_snapshot(source)
        replacement = tmp_path / "next.gz"
        replacement.write_bytes(
            gzip.compress(gzip.decompress(snapshot.read_bytes()) + b"\n")
        )
        replacement.replace(snapshot)
        return result

    def refresh_plants(parsed):
        replacement = tmp_path / "next.json"
        replacement.write_text(json.dumps(dict(parsed, seed=0)), encoding="utf-8")
        replacement.replace(recipe)
        return generate(parsed)

    monkeypatch.setattr(phase01, "load_snapshot", refresh_weather)
    monkeypatch.setattr(phase01, "generate", refresh_plants)
    files = phase01.build(snapshot)
    assert snapshot.read_bytes() != SNAPSHOT.read_bytes()
    assert recipe.read_bytes() != original_recipe.read_bytes()
    assert files["manifest.json"] == (SAVED / "manifest.json").read_bytes()


@pytest.mark.parametrize("compressed", [True, False])
def test_snapshot_size_limit_before_and_after_decompression(tmp_path, compressed):
    path = tmp_path / "oversize.gz"
    payload = b" " * 4_000_001
    path.write_bytes(gzip.compress(payload) if compressed else payload)
    with pytest.raises(ValueError, match="snapshot exceeds size limit"):
        phase01.build(path)


def test_corrupt_weather_snapshot_stops_before_publication(
    tmp_path, monkeypatch, capsys
):
    path, out = tmp_path / "bad.gz", tmp_path / "out"
    raw = bytearray(gzip.compress(b"[]", mtime=0))
    raw[10] = 7  # Reserved DEFLATE block type after the ten-byte gzip header.
    path.write_bytes(raw)
    monkeypatch.setattr(
        sys, "argv", ["phase01", "--snapshot", str(path), "--out", str(out)]
    )
    with pytest.raises(SystemExit) as error:
        phase01.main()
    assert error.value.code == 2
    assert "invalid or truncated weather snapshot" in capsys.readouterr().err
    assert not out.exists()


def test_synthetic_weather_preserves_strict_integer_format(tmp_path, monkeypatch):
    path = tmp_path / "synthetic_surat_weather_2025.csv"
    raw = (phase01.DATA / path.name).read_bytes()
    path.write_bytes(raw.replace(b"2025-01-01,", b"2025-01-01,+", 1))
    monkeypatch.setattr(phase01, "DATA", tmp_path)
    with pytest.raises(ValueError, match="canonical"):
        phase01.build(None)


def test_ambiguous_plant_recipe_is_not_silently_reinterpreted(tmp_path, monkeypatch):
    path = tmp_path / "factory.json"
    raw = phase01.RECIPE.read_bytes()
    path.write_bytes(raw.replace(b"{", b'{"seed": 0,', 1))
    monkeypatch.setattr(phase01, "RECIPE", path)
    with pytest.raises(ValueError, match="duplicate JSON key"):
        phase01.build(None)


@pytest.mark.parametrize(
    "change",
    [
        {"generator": "paired-plants-v2"},
        {"cohort": " "},
        {"cohort": None},
        {"year": 2025.0},
    ],
)
def test_reject_unusable_plant_provenance(change):
    recipe = json.loads(phase01.RECIPE.read_bytes())
    with pytest.raises(ValueError):
        plants.generate(recipe | change)
