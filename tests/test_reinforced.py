"""The optional weighted experiment uses a separate, visibly reinforced copy."""

import sys

import pytest
from PIL import Image, ImageChops

from tools.reinforced import reinforced_trials
from zarisql.pairs import solve_pair
from zarisql.pixels import DecodeError
from zarisql.weighted import read_panel


@pytest.mark.parametrize(
    ("ordinary", "weighted", "solution"),
    [
        ((640, 2), (6740, 21), (300, 340)),
        ((640, 2), (6720, 21), (320, 320)),
        ((-53, 1), (-583, 11), (None, -53)),
        ((0, 1), (0, 10), (0, None)),
        ((0, 0), (0, 0), (None, None)),
    ],
)
def test_day_weights_preserve_validity(ordinary, weighted, solution):
    assert solve_pair((10, 11), ordinary, weighted, (-1000, 1000)) == solution


@pytest.mark.parametrize(
    ("indices", "ordinary", "weighted"),
    [
        ((10, 11, 12), (640, 2), (6740, 21)),
        ((10, 10), (640, 2), (6740, 21)),
        ((10, 12), (640, 2), (6741, 22)),
        ((10, 11), (640, 2), (6740, 20)),
        ((10, 11), (640, 1), (6740, 10)),
        ((10, 11), (640, 2), (9000, 21)),
    ],
)
def test_never_round_or_accept_inconsistent_pair(indices, ordinary, weighted):
    with pytest.raises(ValueError):
        solve_pair(indices, ordinary, weighted, (-1000, 1000))


@pytest.mark.skipif(sys.platform != "linux", reason="Day 3 reader isolation uses Linux")
def test_reinforcement_distinguishes_both_answers_after_identical_damage(tmp_path):
    reports = reinforced_trials(tmp_path)
    assert [r["recovered"] for r in reports] == [16, 16]
    assert [r["values_tenths"] for r in reports] == [
        [300, 340, 340, 300],
        [320, 320, 320, 320],
    ]
    assert all(r["silent_wrong"] == 0 and r["control_bytes"] == 252 for r in reports)
    a, b = [tmp_path / r["file"] for r in reports]
    with Image.open(a) as left, Image.open(b) as right:
        diff = ImageChops.difference(left, right).getbbox()
        assert diff and diff[0] >= 4992
        left.paste((0, 0, 0), (4992, 192, 5120, 320))
        left.save(tmp_path / "broken.png")
    with (tmp_path / "broken.png").open("rb") as stream, pytest.raises(DecodeError):
        read_panel(stream)
