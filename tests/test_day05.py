"""Day 5 acceptance cases on fresh reads, before and after revealing the CSV."""

import sys
from copy import deepcopy
from pathlib import Path

import pytest

from tools.day05 import compare_factory, examples, show
from tools.grids import ROOT
from tools.measure import measurements
from zarisql.contract import FACTORY


@pytest.fixture(scope="module")
def live():
    if sys.platform != "linux":
        pytest.skip("isolated reader requires Linux")
    real_open = Path.open

    def without_answers(path, *args, **kwargs):
        if path.suffix in (".csv", ".json") and path.resolve().is_relative_to(ROOT):
            pytest.fail(f"read {path} before the SQL queries finished")
        return real_open(path, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Path, "open", without_answers)
        return examples()


def test_all_answer_contracts_and_short_demo(live, capsys):
    engine, answers, _ = live
    assert {x["status"] for x in answers.values()} == {
        "VERIFIED",
        "RECOVERED",
        "BOUNDED",
        "UNKNOWN",
        "INVALID",
        "UNSUPPORTED",
    }
    for answer in answers.values():
        for key in ("template", "unit", "coverage", "assumptions", "evidence"):
            assert answer[key]
        assert "denominator" in answer and "result" in answer
        if answer["status"] in ("UNKNOWN", "INVALID", "UNSUPPORTED"):
            assert answer["result"] is None
    show(answers, engine)
    output = capsys.readouterr().out
    assert "synthetic" in output and "1.2723%" in output
    assert "30.0, 34.0, 34.0, 30.0" in output
    assert "32.0, 32.0, 32.0, 32.0" in output


def test_direct_inferred_null_and_contradictory_dates(live):
    _, answers, _ = live
    assert answers["direct"]["status"] == "VERIFIED"
    assert answers["direct"]["result"] == "30.2"
    assert answers["null"]["result"] == "source_null"
    repaired = answers["recovered"]
    assert repaired["status"] == "RECOVERED" and repaired["result"] == "32.4"
    assert repaired["residuals"]["controls/day/10"]["remaining"] == [324, 1]
    conflict = answers["contradiction"]
    assert conflict["status"] == "INVALID"
    assert conflict["residuals"]["controls/month/7"]["remaining"] == [324, 1]
    assert conflict["residuals"]["controls/day/10"]["remaining"] == [335, 1]


def test_full_integer_domain_and_two_threshold_witnesses(live):
    _, answers, _ = live
    mean, bounds, predicate = (answers[k] for k in ("mean", "bounds", "threshold"))
    assert mean["status"] == "VERIFIED" and mean["result"] == "32.000"
    assert mean["sum_tenths"] == 1280 and mean["denominator"] == 4
    assert len(mean["residuals"]) == 4
    for group in mean["residuals"].values():
        assert group["remaining"] == [640, 2]
    assert bounds["status"] == "BOUNDED" and bounds["result"] == ["-36.0", "100.0"]
    assert (bounds["tested"], bounds["feasible"]) == (2001, 1361)
    assert predicate["status"] == "UNKNOWN"
    assert {w["reached"]: w["feasible"] for w in predicate["witnesses"]} == {
        False: 39,
        True: 1322,
    }
    for w in predicate["witnesses"]:
        a, b, c, d = w["values_tenths"]
        assert a + b == c + d == a + c == b + d == 640
        assert w["reached"] is (max(a, b, c, d) >= 340)


def test_factory_controls_prove_only_the_aggregate(live):
    _, answers, masked = live
    checks = compare_factory(answers, masked)
    for key in ("intact_month", "masked_month"):
        assert answers[key]["status"] == "VERIFIED"
        assert answers[key]["result"] == "487/38276"
    rate = answers["masked_month"]
    assert rate["coverage"]["eligible"] == 31 and rate["coverage"]["unresolved"] == 2
    assert "controls/month/7" in rate["evidence"]
    assert (
        answers["masked_day"]["status"]
        == answers["lost_controls"]["status"]
        == "UNKNOWN"
    )
    assert answers["shift"]["status"] == "UNSUPPORTED"
    assert (
        answers["zero"]["status"] == "UNKNOWN" and answers["zero"]["denominator"] == 0
    )
    assert checks["eligible_rejected_inspected"]["null_inspected"] == [30, 432, 33894]
    assert checks["eligible_rejected_inspected"]["null_rejected"] == [30, 415, 31474]
    assert {r["rejected"] for r in checks["possible_july_10_counts"]} == {27, 28}

    wrong = deepcopy(answers)
    wrong["masked_month"]["numerator"] -= 1
    with pytest.raises(AssertionError, match="masked_month"):
        compare_factory(wrong, masked)


def test_gold_comparison_preserves_the_records_and_reports_net_bytes():
    case = measurements(repeats=1, cases=[(FACTORY, 2025)], measure_borders=True)[0]
    full = next(f for f in case["formats"] if f["format"] == "png")
    assert full["mismatches"] == 0 and case["rows"] == 365
    cost = case["gold"]
    assert (
        0
        < cost["additional_png_bytes"]
        == full["bytes"] - cost["without_controls_bytes"]
    )
