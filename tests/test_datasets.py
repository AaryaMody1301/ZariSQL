from datetime import date
from itertools import pairwise

import pytest

from zarisql.contract import Slot, build_grid
from zarisql.datasets import generate_records, read_records


@pytest.mark.parametrize("profile", ["surat_weather", "manufacturing"])
@pytest.mark.parametrize(("year", "length"), [(2024, 366), (2025, 365)])
def test_deterministic_daily_examples_contain_real_dates_and_explicit_nulls(
    profile, year, length
):

    records = list(generate_records(profile, year))
    assert records == list(generate_records(profile, year))
    assert len(records) == length
    assert records[0][0] == date(year, 1, 1)
    assert records[-1][0] == date(year, 12, 31)
    assert all(b[0] > a[0] for a, b in pairwise(records))
    assert (date(2024, 2, 29) in dict(records)) == (year == 2024)
    grid = build_grid(profile, year, records)
    assert grid[1][30] is Slot.NON_DATE
    for values in zip(*(row for _, row in records), strict=True):
        assert values.count(None) == 1
        assert len(set(values)) > 2
    if profile == "manufacturing":
        assert any(row[0] == 0 for _, row in records)
    else:
        assert any(row[3] is not None and 200 < row[3] < 400 for _, row in records)


def test_csv_parsing_preserves_zero_null_and_order(tmp_path):

    path = tmp_path / "values.csv"
    path.write_text(
        "date,forecast_24h_tenths_c,forecast_72h_tenths_c,"
        "forecast_168h_tenths_c,era5_tenths_c\n"
        "2024-02-29,-3,,0,319\n"
    )
    assert list(read_records(path, "surat_weather")) == [
        (date(2024, 2, 29), (-3, None, 0, 319))
    ]


@pytest.mark.parametrize(
    "row",
    [
        "2025-02-29,5,4,3,0",
        "2024-04-31,5,4,3,0",
        "20240105,5,4,3,0",
        "2024-01-05,5,4,3",
        "2024-01-05,5,4,3,0,9",
        "2024-01-05,5,4,3.0,0",
        "2024-01-05,5,4,3,ERASED",
        "2024-01-05,5,4,3,1_000",
        "2024-01-05,5,4,3, 1",
    ],
)
def test_reject_invalid_csv_record_with_line_context(tmp_path, row):

    path = tmp_path / "bad.csv"
    path.write_text(
        "date,units_produced,units_inspected,units_rejected,downtime_minutes\n"
        + row
        + "\n"
    )
    with pytest.raises(ValueError, match="bad.csv:2"):
        list(read_records(path, "manufacturing"))


def test_swapped_units_cannot_silently_pass_as_valid_columns(tmp_path):

    path = tmp_path / "wrong_header.csv"
    path.write_text(
        "date,units_produced,units_rejected,units_inspected,downtime_minutes\n"
        "2025-01-01,3,2,1,100\n"
    )
    with pytest.raises(ValueError, match="header"):
        list(read_records(path, "manufacturing"))
