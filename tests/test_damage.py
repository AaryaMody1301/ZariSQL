"""Day 4 experiments on saved image evidence, including the isolated reader."""

import sys
from datetime import date
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from tools.damage import damage_trials, erase

ROOT = Path(__file__).resolve().parents[1]


def test_whole_july_including_checks_is_gone_and_every_other_pixel_survives():
    with Image.open(ROOT / "artwork" / "surat-2025.png") as original:
        erased = erase(original, {date(2025, 7, d) for d in range(1, 32)})
        box = (128, 960, 4096, 1088)
        assert erased.crop(box).getcolors() == [(31 * 128 * 128, (20, 20, 20))]
        diff = ImageChops.difference(original, erased)
        assert diff.getbbox() == box
        diff.paste(0, box)
        assert diff.getbbox() is None


@pytest.fixture(scope="module")
def evidence(tmp_path_factory):
    out = tmp_path_factory.mktemp("damaged")
    return out, damage_trials(out)


pytestmark = pytest.mark.skipif(
    sys.platform != "linux", reason="Day 3 reader isolation uses Linux"
)


def test_july_recovery_and_null_masks_from_isolated_readers(evidence):
    directory, report = evidence
    assert {(row["profile"], row["year"]) for row in report["july"]} == {
        (p, y) for p in ("surat_weather", "manufacturing") for y in (2024, 2025)
    }
    assert sum(row["source_nulls"] for row in report["july"]) > 0
    for case in report["july"]:
        assert (directory / case["file"]).is_file()
        assert case["recovered"] == case["from_columns"] == 124
        assert case["silent_wrong"] == case["unresolved"] == case["inconsistent"] == 0
        assert case["example"]["controls"] == [["column", 10]]


def test_failed_border_checks_remove_support_and_conflicting_deductions_are_flagged(
    evidence,
):
    _, report = evidence
    one = report["one_lost_control"]
    assert one["failed_checks"] == ["day/10"]
    assert one["recovered"] == 124
    assert one["example"]["step"] == 2
    assert ["row", 7] in one["example"]["controls"]
    assert ["column", 10] not in one["example"]["controls"]
    two = report["two_lost_controls"]
    assert two["failed_checks"] == ["day/10", "day/11"]
    assert (two["recovered"], two["unresolved"]) == (116, 8)
    bad = report["contradiction"]
    assert bad["inconsistent"] == 1 and bad["recovered"] == 3
    assert bad["example"]["state"] == "inconsistent" and "value" not in bad["example"]
    assert bad["deductions"][0] != bad["deductions"][1]
    check = report["damaged_flower"]
    assert check["code"] == "bad_check" and check["unresolved"] == 4
    assert check["recovered"] == 0
    assert all(r["silent_wrong"] == 0 for r in (one, two, bad, check))


def test_four_holes_require_witnesses_and_still_prove_a_mean(evidence):
    directory, report = evidence
    proof = report["rectangle"]
    assert proof["all_surviving_constraints"] and proof["identical_pixels"]
    assert proof["completions_tenths"] == [[300, 340, 340, 300], [320, 320, 320, 320]]
    assert proof["reached_34"] == [True, False]
    assert proof["row_residuals"] == proof["column_residuals"] == [[640, 2], [640, 2]]
    assert proof["mean_c"] == 32
    assert (
        proof["unresolved"] == 16 and proof["recovered"] == proof["silent_wrong"] == 0
    )
    file_a, file_b = proof["files"]
    with Image.open(directory / file_a) as a, Image.open(directory / file_b) as b:
        assert a.tobytes() == b.tobytes()
        for y in (832, 960):
            for x in (1280, 1408):
                assert a.crop((x, y, x + 128, y + 128)).getcolors() == [
                    (16384, (20, 20, 20))
                ]
