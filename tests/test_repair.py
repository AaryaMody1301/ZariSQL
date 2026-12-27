"""Calendar boundary tests. Only the outside comparator sees the source records."""

from datetime import date, timedelta
from itertools import product

import pytest

from tools.grids import grid_trials
from zarisql.contract import FACTORY, WEATHER
from zarisql.recovery import Gap
from zarisql.repair import recover_fields, recover_report


@pytest.mark.parametrize(
    ("profile", "year"), list(product((WEATHER, FACTORY), (2024, 2025)))
)
def test_all_months_and_every_single_date_against_withheld_csv(profile, year):
    results = grid_trials(profile, year)
    length = 366 if year == 2024 else 365
    for name, masks in [("months", 12), ("dates", length)]:
        case = results[name]
        assert case["trials"] == masks
        assert case["recovered"] == length * 4
        assert case["source_nulls"] == 4
        assert case["silent_wrong"] == case["unresolved"] == case["inconsistent"] == 0


def test_impossible_factory_relationship_rejected_after_single_field_deductions():
    day = date(2024, 2, 29)
    cells = {day: (Gap.ERASED,) * 4}
    controls = {("day", 29): ((4, 1), (5, 1), (2, 1), (0, 1))}
    result = recover_fields(FACTORY, cells, controls)
    assert all(f.state == "inconsistent" and f.value is Gap.ERASED for f in result[day])


def test_one_missing_field_keeps_the_other_three_direct():
    day = date(2024, 2, 29)
    result = recover_fields(
        WEATHER,
        {day: (0, None, Gap.ERASED, -2)},
        {("day", 29): ((0, 1), (0, 0), (0, 0), (-2, 1))},
    )
    assert [f.state for f in result[day]] == ["direct", "direct", "recovered", "direct"]
    assert [f.value for f in result[day]] == [0, None, None, -2]


def test_report_cannot_drop_an_unknown_address_or_supply_stale_values():
    report = {
        "header": {"profile": WEATHER, "year": 2025},
        "rows": {},
        "evidence": {},
        "controls": {"month": {}, "day": {}},
    }
    with pytest.raises(ValueError, match="evidence"):
        recover_report(report)
    report["evidence"] = {
        (date(2025, 1, 1) + timedelta(days=n)).isoformat(): ["erased"] * 4
        for n in range(365)
    }
    report["rows"]["2025-01-01"] = [1] * 4
    with pytest.raises(ValueError, match="evidence"):
        recover_report(report)
