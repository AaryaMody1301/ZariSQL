"""Layout 2 recovery checks at the visible and numeric boundaries."""

from datetime import date
from io import BytesIO

import pytest
from PIL import Image

from tools.damage import HOLES, _flip, completions, erase
from tools.grids import ROOT
from tools.phase02 import png
from zarisql.contract import FACTORY, WEATHER
from zarisql.core import Domain, Gap, Grid, solve
from zarisql.decode import read_panel, read_weighted
from zarisql.pixels import DecodeError
from zarisql.repair import recover_report
from zarisql.stitches import header, weighted_bytes
from zarisql.weave import render

LAB = ROOT / "web/public/lab"


def test_witnesses_and_full_raster_equality():
    a, b = completions()
    with (
        Image.open(LAB / "basic.png") as base,
        render(WEATHER, 2025, b.items(), "lagoon", series="synthetic-weather") as other,
        erase(base, HOLES) as left,
        erase(other, HOLES) as right,
    ):
        assert left.tobytes() == right.tobytes()
        assert [max(t[d][0] for d in HOLES) >= 340 for t in (a, b)] == [True, False]
        rows = recover_report(read_panel(BytesIO(png(left))))
        assert all(f.state == "unresolved" for d in HOLES for f in rows[d])


def test_damaged_rail_and_remaining_constraints():
    with (
        Image.open(LAB / "reinforced.png") as original,
        erase(original, HOLES) as panel,
    ):
        for m in (6, 7):
            _flip(panel, 5056 - 18, 128 + 128 * m - 46)
            report = read_panel(BytesIO(png(panel)))
            assert str(m) not in report["weighted"]
            assert {"at": f"weighted/{m}", "code": "bad_check"}.items() <= report[
                "issues"
            ][-1].items()
            rows = recover_report(report)
            assert all(
                f.state == ("recovered" if m == 6 else "unresolved")
                for d in HOLES
                for f in rows[d]
            )
        _flip(panel, 4160 - 18, 1792 - 46)
        with pytest.raises(DecodeError):
            read_panel(BytesIO(png(panel)))


def test_unpaired_moment_vetoes_conflicting_column():
    target = date(2025, 7, 10)
    with (
        Image.open(LAB / "reinforced.png") as original,
        erase(original, [target]) as panel,
    ):
        _flip(panel, 4160 - 18, 128 + 128 * 7 - 46)
        report = read_panel(BytesIO(png(panel)))
    assert recover_report(report)[target][0].state == "recovered"
    report["controls"]["day"]["10"][0][0] += 1
    assert recover_report(report)[target][0].state == "inconsistent"


@pytest.mark.parametrize(
    "profile,series,value,pair",
    [
        (FACTORY, "synthetic-factory", (4094, 4094, 4094, 1440), [2030624, 496]),
        (WEATHER, "synthetic-weather", (-1000, None, 0, 10), [-496000, 496]),
    ],
)
def test_extreme_month(profile, series, value, pair):
    meta = header(profile, 2025, series=series, reinforced=True)
    data = weighted_bytes(meta, 1, [value] * 31)[:-2]
    assert read_weighted(data, profile, 31, 1)[0] == pair
    with pytest.raises(DecodeError):
        read_weighted(data[:-1] + bytes([1]), profile, 31, 1)


def test_nonconsecutive_validity_must_be_attainable():
    grid = Grid(
        Domain("x", 0, 1),
        {(0, i): Gap.ERASED for i in (1, 3, 5)},
        {("row", 0): (0, 2)},
        "W1",
        {("row", 0): (0, 5)},
    )
    assert {f.state for f in solve(grid).values()} == {"inconsistent"}
