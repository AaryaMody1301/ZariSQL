"""Compare the SQL with hand examples and independent reductions."""

from datetime import date
from math import sqrt

import pytest

from tools.input_metrics import factory_metrics, weather_metrics
from tools.phase01 import DATA
from tools.surat import load_snapshot


def test_weather_hand_example_pairwise_versus_common_and_zero_denominator():
    records = [
        (date(2025, 1, 1), (30, 20, 1, 0)),
        (date(2025, 1, 2), (-20, 10, 10, 20)),
        (date(2025, 1, 3), (50, None, 0, 0)),
        (date(2025, 2, 1), (0, 0, 0, None)),
    ]
    metrics, wins = weather_metrics(records[::-1])
    rows = {(m["period"], m["cohort"], m["lead_hours"]): m for m in metrics}
    # Common 24 h errors +3 and -4 C. Paired 24 h also includes +5 C.
    common = rows["year", "common", 24]
    assert common["pairs"] == 2
    assert common["mae_c"] == 3.5 and common["rmse_c"] == 3.5355
    assert common["bias_c"] == -0.5 and common["max_abs_c"] == 4
    assert rows["year", "paired", 24]["pairs"] == 3
    assert rows["year", "paired", 24]["mae_c"] == 4
    assert rows["year", "paired", 72]["pairs"] == 2
    assert rows["year", "common", 168]["mae_change_vs_24h_c"] == -2.95
    assert rows["year", "paired", 168]["mae_change_vs_24h_c"] is None
    # Ties, unpaired dates and missing references cannot count as strict wins.
    assert wins == {
        "strict_168h_wins": 1,
        "examples_tenths_c": [["2025-01-01", 30, 20, 1, 0]],
    }
    empty = rows["2025-02", "paired", 24]
    assert empty["status"] == "unavailable_no_pairs" and empty["pairs"] == 0
    assert all(empty[key] is None for key in ("mae_c", "rmse_c", "bias_c", "max_abs_c"))


def test_real_year_and_monthly_statistics_against_independent_python():
    records, audit, gaps = load_snapshot(DATA / "snapshots/surat-2025.json.gz")
    assert len(records) == 365 and not gaps and len(audit) == 24
    assert sum(a["hours"] for a in audit) == 2 * 8760
    assert all(a["status"] == 200 and a["missing_hours"] == 0 for a in audit)
    grids = {
        "gfs_global": {"latitude": 21.145462, "longitude": 72.77344, "elevation": 17.0},
        "era5": {"latitude": 21.25, "longitude": 72.75, "elevation": 17.0},
    }
    assert all(a["grid"] == grids[a["requested_model"]] for a in audit)
    assert all(a["returned_model"] is None for a in audit)
    metrics, wins = weather_metrics(records)
    assert len(metrics) == 13 * 2 * 3
    assert (
        wins["strict_168h_wins"]
        == sum(abs(c - r) < min(abs(a - r), abs(b - r)) for _, (a, b, c, r) in records)
        == 113
    )
    assert wins["examples_tenths_c"][0] == ["2025-01-07", 289, 294, 268, 258]
    for m in metrics:
        i = (24, 72, 168).index(m["lead_hours"])
        errors = [
            row[i] - row[3]
            for d, row in records
            if m["period"] in ("year", d.isoformat()[:7])
        ]
        absolute = sum(map(abs, errors))
        squared = sum(v * v for v in errors)
        n = len(errors)
        assert m["pairs"] == n
        assert m["mae_c"] == pytest.approx(absolute / (n * 10), abs=0.00005)
        assert m["rmse_c"] == pytest.approx(sqrt(squared / n) / 10, abs=0.00005)
        assert m["bias_c"] == pytest.approx(sum(errors) / (n * 10), abs=0.00005)
        assert m["max_abs_c"] == max(map(abs, errors)) / 10
        if m["period"] == "year":
            assert (absolute, squared, sum(errors)) == [
                (7539, 229055, 6307),
                (7419, 234747, 5609),
                (7993, 289541, 5689),
            ][i]


def test_factory_rates_use_same_day_pairs_and_expose_unknowns():
    records = [
        (date(2025, 1, 1), (100, 100, 10, 0)),
        (date(2025, 1, 2), (900, 900, 0, 0)),
        (date(2025, 2, 1), (10, 0, 0, 0)),
        (date(2025, 3, 1), (100, None, 7, 0)),
        (date(2025, 3, 2), (100, 90, None, 0)),
    ]
    year, jan, feb, mar = factory_metrics(records)
    assert jan["full_rate_pct"] == 1 and jan["unweighted_daily_mean_pct"] == 5
    assert feb["full_status"] == "unavailable_zero_inspections"
    assert feb["full_rate_pct"] is None and feb["matched_rate_pct"] is None
    assert mar["matched_status"] == "unavailable_no_pairs"
    assert mar["matched_days"] == 0 and mar["matched_inspected"] is None
    assert year["matched_rejected"] == 10 and year["matched_inspected"] == 1000
    assert year["matched_days"] == 3 and year["matched_rate_pct"] == 1
    assert (
        year["full_rate_pct"] is None
        and year["full_status"] == "unknown_incomplete_cohort"
    )
