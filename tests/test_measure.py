"""Measurements must preserve the exact Day 1 inputs."""

from importlib.util import find_spec
from pathlib import Path

from tools.measure import measurements
from zarisql.contract import FACTORY, WEATHER


def test_both_comparators_and_panel_match_source_data():
    results = measurements(repeats=1, cases=[(WEATHER, 2024)])
    record = results[0]
    sizes = {item["format"]: item["bytes"] for item in record["formats"]}
    assert record["rows"] == 366
    if find_spec("pyarrow") is not None:
        assert sizes["parquet"] > 0
    assert sizes["csv"] == 9956
    assert (
        sizes["png"]
        == (Path(__file__).resolve().parents[1] / "artwork" / "surat-2024.png")
        .stat()
        .st_size
    )
    for item in record["formats"]:
        assert item["encode_ms"] > 0 and item["decode_ms"] > 0
        assert item["mismatches"] == 0


def test_benchmark_flags_unavailable_parquet(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "pyarrow", None)
    report = measurements(repeats=1, cases=[(FACTORY, 2025)])[0]
    assert "unavailable" in report["parquet"]
    assert {item["format"] for item in report["formats"]} == {"csv", "png"}
