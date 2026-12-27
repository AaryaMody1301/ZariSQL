from datetime import date, timedelta

import pytest

from zarisql.contract import Slot, build_grid, controls


def year_rows(year, values):
    start = date(year, 1, 1)
    length = (date(year, 12, 31) - start).days + 1
    return [(start + timedelta(days=i), values) for i in range(length)]


@pytest.mark.parametrize(("year", "days"), [(2024, 366), (2025, 365)])
def test_padding_is_distinct_from_a_valid_zero_and_a_source_null(year, days):

    values = (0, None, -12, 71)
    grid = build_grid("surat_weather", year, year_rows(year, values))
    assert len(grid) == 12
    assert all(len(row) == 31 for row in grid)
    assert sum(cell is not Slot.NON_DATE for row in grid for cell in row) == days
    assert grid[1][28] == (values if year == 2024 else Slot.NON_DATE)
    assert grid[1][29] is Slot.NON_DATE
    assert grid[3][30] is Slot.NON_DATE
    assert grid[11][30] == values


def test_controls_use_signed_tenths_and_independent_denominators():

    records = dict(year_rows(2024, (None,) * 4))
    records[date(2024, 1, 29)] = (0, None, 20, 0)
    records[date(2024, 2, 29)] = (-14, 3, None, 11)
    records[date(2024, 2, 1)] = (4, 6, None, 0)
    totals = controls(build_grid("surat_weather", 2024, records.items()))
    assert len(totals) == 12 + 31 + 1
    assert totals["month", 2] == ((-10, 2), (9, 2), (0, 0), (11, 2))
    assert totals["day", 29] == ((-14, 2), (3, 1), (20, 1), (11, 2))
    assert totals["year", 0] == ((-10, 3), (9, 2), (20, 1), (11, 3))


def test_long_month_and_year_totals_do_not_wrap_at_twelve_bits():

    grid = build_grid("manufacturing", 2025, year_rows(2025, (4094, 123, 0, 1440)))
    totals = controls(grid)
    assert totals["month", 7][0] == (126914, 31)
    assert totals["day", 31][1] == (861, 7)
    assert totals["day", 29][2] == (0, 11)
    assert totals["year", 0][3] == (525600, 365)


def test_erased_measurement_must_not_be_recounted_as_a_source_null():

    grid = build_grid("manufacturing", 2024, year_rows(2024, (3, 2, 1, 0)))
    damaged = ((Slot.ERASED, *grid[0][1:]), *grid[1:])
    with pytest.raises(ValueError, match="erased"):
        controls(damaged)


@pytest.mark.parametrize("problem", ["duplicate", "missing", "wrong year", "erased"])
def test_invalid_or_incomplete_source_cannot_become_a_calendar(problem):

    rows = year_rows(2024, (4, 3, 2, 0))
    if problem == "duplicate":
        rows[-1] = rows[0]
    if problem == "missing":
        del rows[59]  # leap day
    if problem == "wrong year":
        rows[-1] = (date(2025, 1, 1), rows[-1][1])
    if problem == "erased":
        rows[-1] = (date(2024, 12, 31), Slot.ERASED)
    with pytest.raises(ValueError, match=problem):
        build_grid("manufacturing", 2024, rows)


@pytest.mark.parametrize(
    ("profile", "values"),
    [
        ("surat_weather", (-1001, 0, 0, 0)),
        ("surat_weather", (0, 1001, 0, 0)),
        ("surat_weather", (0, 0, 3.5, 0)),
        ("surat_weather", (0, 0, 0, False)),
        ("surat_weather", (0, None, 0)),
        ("manufacturing", (4095, 10, 2, 0)),
        ("manufacturing", (4, 3, -1, 0)),
        ("manufacturing", (4, 3, 0, 1441)),
        ("manufacturing", (4, 5, 3, 0)),
        ("manufacturing", (4, 3, 4, 0)),
        ("manufacturing", (4, None, 5, 0)),
    ],
)
def test_reject_invalid_units_and_impossible_counts(profile, values):

    with pytest.raises(ValueError, match="2025-01-01"):
        build_grid(profile, 2025, year_rows(2025, values))


@pytest.mark.parametrize(
    ("profile", "values"),
    [
        ("surat_weather", (-1000, 0, 1000, None)),
        ("manufacturing", (4094, 4094, 4094, 1440)),
        ("manufacturing", (0, 0, 0, 0)),
    ],
)
def test_inclusive_boundaries_are_accepted_in_any_input_order(profile, values):

    rows = year_rows(2025, values)
    rows[0] = (date(2025, 1, 1), (None,) * 4)
    grid = build_grid(profile, 2025, reversed(rows))
    assert grid[0][0] == (None,) * 4
    assert grid[11][30] == values
