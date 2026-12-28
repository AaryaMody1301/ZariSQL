"""Two independently prepared paths must yield the same grids and findings."""

from datetime import date
from io import BytesIO

import pytest

from tools.damage import ART, HOLES, completions, erase
from tools.day03 import expected, holdout
from tools.reinforced import _weighted
from zarisql.contract import FACTORY, WEATHER, build_grid, controls
from zarisql.core import Gap, Padding
from zarisql.decode import read_panel
from zarisql.repair import report_evidence, table_evidence
from zarisql.weave import render
from zarisql.weighted import read_panel as read_weighted


def masked_table(profile, year, records, hidden, *, weighted=None):
    # Store the controls before loss. Neither adapter receives the withheld rows.
    blocks = controls(build_grid(profile, year, records.items()))
    del blocks["year", 0]
    cells = {d: (Gap.ERASED,) * 4 if d in hidden else row for d, row in records.items()}
    return table_evidence(profile, cells, blocks, weighted=weighted)


@pytest.mark.parametrize(("profile", "year"), [(WEATHER, 2025), (FACTORY, 2024)])
def test_fresh_image_and_table_agree_including_nulls_and_ambiguity(profile, year):
    truth = dict(holdout(profile, year, seed=70001))
    rectangle = {d.replace(year=year) for d in HOLES}
    # First three holdout records are zero, boundary and all-null respectively.
    chain = {date(year, 1, d) for d in (1, 2, 3)} | {date(year, 2, 2)}
    if year == 2024:
        chain.add(date(year, 2, 29))
    hidden = rectangle | chain
    plain = masked_table(profile, year, truth, hidden)
    with (
        render(profile, year, truth.items(), "lac") as original,
        erase(original, hidden) as panel,
    ):
        stream = BytesIO()
        panel.save(stream, format="PNG")
    stream.seek(0)
    picture = report_evidence(read_panel(stream))
    assert picture == plain
    assert [field.domain.scale for field in picture.fields] == [
        int(profile == WEATHER)
    ] * 4
    findings = picture.recover()
    assert findings == plain.recover()
    for day in chain:
        assert all(f.state == "recovered" and f.trace for f in findings[day])
        assert tuple(f.value for f in findings[day]) == truth[day]
    for day in rectangle:
        assert all(
            f.state == "unresolved" and f.source_null is None for f in findings[day]
        )


def test_same_erased_input_with_and_without_explicit_w1():
    truth = next(completions())
    weights = {
        ("month", m): tuple(map(tuple, _weighted(truth, m))) for m in range(1, 13)
    }
    plain = masked_table(WEATHER, 2025, truth, HOLES, weighted=weights)
    with (ART / "day04/weighted-a.png").open("rb") as stream:
        report = read_weighted(stream)
    with pytest.raises(ValueError, match="version"):
        report_evidence(report)
    picture = report_evidence(report, version="W1")
    assert picture == plain
    results = picture.recover()
    assert results == plain.recover()
    for day in HOLES:
        assert tuple(f.value for f in results[day]) == truth[day]
        assert all(f.trace[0].weighted is not None for f in results[day])
    with (ART / "day04/four-a.png").open("rb") as stream:
        basic = read_panel(stream)
    with pytest.raises(ValueError, match="version"):
        report_evidence(basic, version="W1")
    ambiguous = report_evidence(basic).recover()
    assert all(f.state == "unresolved" for day in HOLES for f in ambiguous[day])


def test_calendar_adapter_rejects_implicit_aliases_and_padding():
    day = date(2025, 1, 1)
    with pytest.raises(ValueError, match="padding"):
        table_evidence(WEATHER, {day: (Padding.STRUCTURAL,) * 4}, {})
    report = expected(WEATHER, 2025, holdout(WEATHER, 2025, 70002))
    months = report["controls"]["month"]
    months["01"] = months["1"]
    with pytest.raises(ValueError, match="index"):
        report_evidence(report)


@pytest.mark.parametrize(
    ("attribute", "wrong"), [("name", "unrelated"), ("scale", 0), ("scale", True)]
)
def test_report_cannot_relabel_or_rescale_stored_integers(attribute, wrong):
    report = expected(WEATHER, 2025, holdout(WEATHER, 2025, 70003))
    report["header"]["fields"][0][attribute] = wrong
    with pytest.raises(ValueError, match="order or scale"):
        report_evidence(report)
