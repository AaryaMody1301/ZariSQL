"""Test the parent-side comparison and the isolated pixel-only handoff."""

import sys
from copy import deepcopy
from datetime import date
from pathlib import Path

import pytest
from PIL import Image

from tools.day03 import compare, expected, holdout, isolated_read, trials
from zarisql.contract import FACTORY, WEATHER, build_grid

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("profile", [WEATHER, FACTORY])
@pytest.mark.parametrize("year", [2024, 2025])
def test_seeded_inputs_cover_distinct_values_and_masks(profile, year):
    first = holdout(profile, year, 678)
    assert first == holdout(profile, year, 678)
    second = holdout(profile, year, 679)
    assert first != second
    build_grid(profile, year, first)
    assert len(first) == (366 if year == 2024 else 365)
    assert first[0][1] == (0, 0, 0, 0)
    assert any(all(v is None for v in values) for _, values in first)
    assert [[v is None for v in row] for _, row in first] != [
        [v is None for v in row] for _, row in second
    ]


def test_comparator_checks_types_metadata_dates_masks_and_each_control():
    rows = [(date(2024, 2, 29), (-3, None, 0, 1))]
    truth = expected(WEATHER, 2024, rows)
    assert truth["controls"]["month"]["2"] == [[-3, 1], [0, 0], [0, 1], [1, 1]]
    assert truth["controls"]["day"]["29"] == truth["controls"]["month"]["2"]
    observed = deepcopy(truth)
    assert compare(truth, observed) == 0
    observed["header"]["fields"][0]["scale"] = 0
    observed["evidence"]["2024-02-29"][1] = "value"
    observed["rows"]["2024-02-29"][2] = False
    observed["controls"]["day"]["29"][2][0] = 1
    assert compare(truth, observed) == 4
    observed["rows"]["2024-02-30"] = observed["rows"].pop("2024-02-29")
    assert compare(truth, observed) > 0


@pytest.mark.skipif(sys.platform != "linux", reason="Linux seccomp isolation")
def test_isolated_input_uses_only_reencoded_pixels(tmp_path):
    # A false ancillary claim must disappear before the reader sees the file.
    from PIL.PngImagePlugin import PngInfo

    decoy = PngInfo()
    decoy.add_text("profile", "manufacturing")
    wrong = tmp_path / "factory-2030.png"
    with Image.open(ROOT / "artwork" / "surat-2024.png") as panel:
        panel.save(wrong, pnginfo=decoy)
    with Image.open(wrong) as panel:
        decoded = isolated_read(panel)
    assert decoded["status"] == "ok"
    assert decoded["header"]["profile"] == WEATHER
    assert decoded["rows"]["2024-02-29"] == [258, 265, 300, 270]


def test_trials_use_multiple_seeds_and_detect_a_bad_answer(monkeypatch):
    import tools.day03 as experiment

    def fake_reader(profile, year, records, palette):
        report = expected(profile, year, records)
        if profile == FACTORY and year == 2024:
            report["rows"]["2024-02-29"][2] = "wrong"
        return report

    monkeypatch.setattr(experiment, "round_trip", fake_reader)
    results = trials(700)
    for profile in (WEATHER, FACTORY):
        for year in (2024, 2025):
            cases = [
                r for r in results if r["profile"] == profile and r["year"] == year
            ]
            assert len({case["seed"] for case in cases}) >= 2
            for case in cases:
                assert bool(case["mismatches"]) == (profile == FACTORY and year == 2024)
    assert sum("changed" in case for case in results) >= 2
