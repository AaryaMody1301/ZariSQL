"""Exercise the guarded SQL against typed evidence, without rendering a panel."""

import sys
from datetime import date, timedelta

import pytest

from tools.damage import HOLES
from tools.day03 import expected
from zarisql.contract import FACTORY, WEATHER
from zarisql.queries import FORECAST, open_panel

FIRST = date(2025, 1, 1)


def evidence(profile, default, edits=None, hidden=()):
    records = dict.fromkeys((FIRST + timedelta(days=i) for i in range(365)), default)
    records.update(edits or {})
    report = expected(profile, 2025, records.items())
    for day in hidden:
        key = day.isoformat()
        del report["rows"][key]
        report["evidence"][key] = ["erased"] * 4
    return report


@pytest.fixture(autouse=True)
def fallback(monkeypatch):
    # Run these edge cases through the stdlib fallback even with DuckDB installed.
    monkeypatch.setitem(sys.modules, "duckdb", None)


def test_zero_null_recovered_null_and_unobserved_are_distinct():
    second, third = FIRST + timedelta(days=1), FIRST + timedelta(days=2)
    report = evidence(
        WEATHER, (0,) * 4, {second: (None,) * 4, third: (None,) * 4}, [third]
    )
    with open_panel(report, "typed") as q:
        assert q.engine.startswith("SQLite")
        assert q.forecast(1, 1)["result"] == "0.0"
        assert q.forecast(1, 2)["result"] == "source_null"
        assert q.forecast(1, 2)["status"] == "VERIFIED"
        assert q.forecast(1, 3)["status"] == "RECOVERED"
        assert q.forecast(1, 3)["result"] == "source_null"
        assert q.forecast(1, 3)["denominator"] == 0
    report["controls"] = {"day": {}, "month": {}}
    with open_panel(report, "no borders") as q:
        result = q.forecast(1, 3)
        assert result["status"] == "UNKNOWN"
        assert result["denominator"] is result["result"] is None


def test_broken_flower_is_never_a_repair():
    report = evidence(WEATHER, (1,) * 4, hidden=[FIRST])
    report["evidence"][FIRST.isoformat()] = ["bad_check"] * 4
    with open_panel(report, "bad check") as q:
        assert q.forecast(1, 1)["status"] == "UNKNOWN"
        assert q.forecast(1, 1)["reason"] == "damaged evidence"


def test_decode_control_mismatch_survives_omission_of_the_bad_border():
    report = evidence(WEATHER, (0,) * 4)
    del report["controls"]["month"]["1"]
    report["issues"] = [
        {"code": "control_mismatch", "at": "month/1", "detail": "disagreement"}
    ]
    with open_panel(report, "bad total") as q:
        assert q.forecast(1, 1)["status"] == "INVALID"
        assert q.forecast(1, 1)["result"] is None


def test_new_residuals_determine_mean_and_bounds_without_inserting_witnesses():
    # Include a known source null outside the erased block on a contributing row.
    edits = {d: (v, 0, 0, 0) for d, v in zip(HOLES, [999, 1000, 995, 999], strict=True)}
    edits[date(2025, 6, 1)] = (None,) * 4
    report = evidence(WEATHER, (-3,) * 4, edits, HOLES)
    with open_panel(report, "asymmetric") as q:
        answers = q.four_holes()
        assert answers["mean"]["result"] == "99.825"
        assert answers["mean"]["denominator"] == 4
        assert answers["bounds"]["result"] == ["99.9", "100.0"]
        assert answers["bounds"]["feasible"] == 2
        assert answers["threshold"]["result"] is True
        assert q.four_holes(threshold=1001)["threshold"]["result"] is False
        assert q.forecast(6, 10)["status"] == "UNKNOWN"
        assert q.db.execute(
            "SELECT COUNT(*), COUNT(amount) FROM cells WHERE field=? AND state='unresolved'",
            (FORECAST,),
        ).fetchone() == (4, 0)


def test_supported_range_can_collapse_to_one_value():
    report = evidence(WEATHER, (-1000,) * 4, hidden=HOLES)
    with open_panel(report, "extreme") as q:
        answer = q.four_holes()["bounds"]
        assert answer["status"] == "RECOVERED"
        assert answer["result"] == "-100.0"
        assert answer["feasible"] == 1


def test_missing_or_partial_counts_cannot_prove_four_numbers():
    report = evidence(WEATHER, (10,) * 4, {HOLES[0]: (None,) * 4}, HOLES)
    for label in ("nullable", "missing"):
        with open_panel(report, label) as q:
            for answer in q.four_holes().values():
                assert answer["status"] == "UNKNOWN" and answer["result"] is None
        report["controls"]["month"].pop("6", None)


def test_infeasible_block_even_though_both_axes_have_the_same_sum():
    report = evidence(WEATHER, (0,) * 4, hidden=HOLES)
    for axis, indices in [("month", ("6", "7")), ("day", ("10", "11"))]:
        for index, total in zip(indices, (2000, -2000), strict=True):
            report["controls"][axis][index][0][0] = total
    with open_panel(report, "impossible") as q:
        assert all(a["status"] == "INVALID" for a in q.four_holes().values())


def test_reject_rate_requires_the_same_dates_in_both_sums():
    # Per-day rates 1 and 0 would average to 1/2. The aggregate is 1/10.
    edits = {
        FIRST: (1, 1, 1, 0),
        date(2025, 1, 2): (10, 9, 0, 0),
        date(2025, 1, 3): (20, 20, None, 0),
        date(2025, 1, 4): (20, None, 10, 0),
    }
    report = evidence(FACTORY, (0, 0, 0, 0), edits, hidden=[FIRST])
    with open_panel(report, "paired") as q:
        answer = q.reject_rate(1)
        assert answer["status"] == "RECOVERED"
        assert answer["result"] == "1/10"
        assert answer["denominator"] == 10
        assert answer["coverage"]["source_null"] == 2
        assert answer["coverage"]["eligible"] == 29
        assert "controls/day/1" in answer["evidence"]
        assert q.reject_rate(2)["status"] == "UNKNOWN"
        assert q.reject_rate(2)["denominator"] == 0
        assert q.reject_rate(2)["result"] is None
        assert q.reject_rate(1, 3)["coverage"]["eligible"] == 0
        assert q.reject_rate(1, 3)["denominator"] is None
        assert q.reject_rate(1, shift="morning")["status"] == "UNSUPPORTED"


def test_equal_partial_counts_can_exclude_different_dates():
    report = evidence(
        FACTORY,
        (20, 10, 2, 0),
        {HOLES[0]: (20, None, 1, 0), HOLES[1]: (20, 9, None, 0)},
        HOLES,
    )
    assert [pair[1] for pair in report["controls"]["month"]["6"][1:3]] == [29, 29]
    with open_panel(report, "different cohorts") as q:
        result = q.reject_rate(6)
        assert result["status"] == "UNKNOWN"
        assert result["result"] is result["denominator"] is None
        assert result["coverage"]["unresolved"] == 2


def test_contradictory_factory_residuals_cannot_certify_a_rate():
    report = evidence(FACTORY, (100, 10, 1, 0), hidden=HOLES)
    # All per-field sums are in range and agree. Jointly they would require
    # 42 rejections in the 20 inspections left in June's two missing days.
    for axis, index in [("month", "6"), ("day", "10")]:
        report["controls"][axis][index][2][0] += 40
    with open_panel(report, "impossible factory") as q:
        answer = q.reject_rate(6)
        assert answer["status"] == "INVALID"
        assert answer["result"] is None


def test_a_recovered_null_changes_the_cohort_even_if_all_eligible_pairs_are_direct():
    report = evidence(FACTORY, (20, 10, 2, 0), {FIRST: (20, 5, None, 0)}, [FIRST])
    with open_panel(report, "recovered null") as q:
        answer = q.reject_rate(1)
        assert answer["status"] == "RECOVERED"
        assert answer["coverage"]["source_null"] == 1
        assert answer["coverage"]["eligible"] == 30
        assert answer["denominator"] == 300
        assert "controls/day/1" in answer["evidence"]


def test_whole_month_does_not_need_individual_repairs_if_both_totals_survive():
    report = evidence(FACTORY, (20, 10, 2, 0), hidden=[FIRST])
    with open_panel(report, "full counts") as q:
        assert q.reject_rate(1, 1)["status"] == "RECOVERED"
        answer = q.reject_rate(1)
        assert answer["status"] == "VERIFIED"
        assert answer["denominator"] == 310
        assert "controls/month/1" in answer["evidence"]


def test_each_margin_can_be_ordered_while_the_dates_cannot():
    report = evidence(FACTORY, (0,) * 4, hidden=HOLES)
    # The first two fields must have a zero upper left cell. Rejections
    # require 4094 there, even though every group has ordered totals.
    for axis, keys in [("month", ("6", "7")), ("day", ("10", "11"))]:
        for i in range(3):
            report["controls"][axis][keys[0]][i][0] = 4094
            report["controls"][axis][keys[1]][i][0] = 0 if i == 2 else 8188
    with open_panel(report, "incompatible at one address") as q:
        assert q.reject_rate(6)["status"] == "INVALID"
        assert q.reject_rate(7, 10)["status"] == "INVALID"
