"""Layout 2 reference samples, blind reads, failure boundaries and erasures."""

import json
import sys
from binascii import crc_hqx
from calendar import isleap
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageOps

from tools.damage import ART, HOLES, JULY, completions, erase
from tools.day03 import compare, expected, holdout, isolated_read
from tools.phase02 import EXAMPLES, INPUTS, png, verify
from tools.tabular import parse_csv
from zarisql.contract import COLUMNS, FACTORY, SERIES, WEATHER, series_metadata
from zarisql.decode import DecodeError, read_panel
from zarisql.pixels import bit
from zarisql.repair import recover_report, report_evidence
from zarisql.stitches import border_bytes, day_bytes, header
from zarisql.weave import MEDALLION, MOTIF, STITCHES, _sew, render
from zarisql.weighted import read_panel as read_w1

PANELS = ART / "phase02"
SURAT = PANELS / "surat-2025.png"
VECTORS = Path(__file__).parent / "vectors/visible"


def read(image):
    return read_panel(BytesIO(png(image, 1)))


@pytest.mark.parametrize("name", EXAMPLES)
def test_published_examples_and_stripped_pixels_match_phase01(name):
    table, _ = EXAMPLES[name]
    profile = SERIES[name].profile
    columns = ["date", *COLUMNS[profile]]
    rows = parse_csv(columns, (INPUTS / f"tables/{table}.csv").read_bytes())
    file = f"{name}-2025.png"
    data = (PANELS / file).read_bytes()
    result = verify(name, rows, data)
    report = json.loads((PANELS / "verification.json").read_bytes())
    assert result == report["panels"][file]
    assert sum(report["bits_per_2025_panel"].values()) == 31132
    assert result["control_pairs"] == 172
    assert result["source_nulls"] == (0 if name == "surat" else 4)
    actual = read_panel(BytesIO(data))
    assert actual["header"]["columns"] == columns
    if name == "surat":
        assert actual["header"]["sources"] == ["OPEN_METEO", "gfs_global", "era5"]
        assert actual["header"]["origin"] == "real"
        assert actual["header"]["location"] == "SURAT"
        assert actual["header"]["valid_minute_utc"] == 540
        assert actual["rows"]["2025-01-01"] == [309, 313, 323, 264]
    else:
        assert actual["header"]["sources"] == ["SYNTHETIC"]
        assert actual["header"]["origin"] == "synthetic"
        assert actual["header"]["location"] == name.upper().replace("-", "_")
        assert actual["header"]["valid_minute_utc"] is None
    report_evidence(actual)


@pytest.mark.parametrize(
    "stem,profile,palette,meta,days,january",
    [
        (
            "weather",
            WEATHER,
            "lagoon",
            "5a415249020107f001010c08451c73021c01024789",
            [
                "0003e73e87d012c8",
                "3e83e83e83e8e8c4",
                "ffffffffffff4937",
                "5165104e85131327",
            ],
            "ffff86e8ffffffff0fc00000003e0000f231f0d160",
        ),
        (
            "factory",
            FACTORY,
            "lac",
            "5a415249020207ef01010c80008000ffff04023fc5",
            [
                "ffeffeffe5a079db",
                "00000000000003ca",
                "ffffffffffff2c74",
                "07806400a018551a",
            ],
            "0001efc2f8000f7e17c0007bf0be00015cc1f0c769",
        ),
    ],
)
def test_golden_tiles_and_expected_tables(stem, profile, palette, meta, days, january):
    series = "synthetic-" + stem
    rows = parse_csv(
        ["date", *COLUMNS[profile]], (VECTORS / f"{stem}.csv").read_bytes()
    )
    year, default = rows[0][0].year, rows[0][1]
    assert header(profile, year, series=series).hex() == meta
    for (day, values), packet in zip(rows, days, strict=True):
        assert day_bytes(profile, day, values, series=series).hex() == packet
    pairs = tuple((v * 31, 31) for v in default)
    assert border_bytes(bytes.fromhex(meta), "month", 1, pairs).hex() == january
    # All dates outside the four-day fixture use its first row.
    full = {
        date(year, 1, 1) + timedelta(days=i): default for i in range(365 + isleap(year))
    }
    full.update(rows)
    centers = [
        (64, 128),
        (4160, 1792),
        *((64 + 128 * d, 384) for d in (1, 2, 3, 4, 30)),
        (4160, 256),
    ]
    with (
        render(profile, year, full.items(), palette, series=series) as panel,
        Image.open(VECTORS / f"{stem}.png") as golden,
    ):
        for i, (x, y) in enumerate(centers):
            tile = panel.crop((x - 64, y - 64, x + 64, y + 64))
            assert (
                tile.tobytes()
                == golden.crop((128 * i, 0, 128 * (i + 1), 128)).tobytes()
            )
        report = read(panel)
        assert report["status"] == "ok"
        assert report["controls"]["month"]["1"] == [list(p) for p in pairs]
        assert f"{year}-02-30" not in report["evidence"]
        for day, values in rows:
            assert report["rows"][day.isoformat()] == list(values)
        panel.paste((12, 12, 12), (384, 320, 512, 448))
        damaged = read(panel)
        assert damaged["evidence"][f"{year}-02-02"] == ["value"] * 4
        assert damaged["evidence"][f"{year}-02-03"] == ["erased"] * 4
        assert f"{year}-02-03" not in damaged["rows"]
        recovered = recover_report(damaged)[date(year, 2, 3)]
        assert all(f.state == "recovered" and f.value is None for f in recovered)


@pytest.mark.skipif(sys.platform != "linux", reason="Linux seccomp isolation")
@pytest.mark.parametrize(
    "profile,series,year",
    [
        (WEATHER, "synthetic-weather", 2040),
        (FACTORY, "synthetic-factory", 2041),
        (WEATHER, "custom-weather", 2042),
        (FACTORY, "custom-factory", 2044),
    ],
)
def test_unseen_year_in_isolated_reader(profile, series, year):
    rows = holdout(profile, year, seed=7261 + year)
    with render(profile, year, rows, "lac", series=series) as panel:
        # No glyphs, pallu, filename, source or answer tables are needed.
        panel.paste((20, 20, 20), (4224, 0, 5120, 1920))
        panel.paste((20, 20, 20), (128, 0, 4096, 192))
        result = isolated_read(ImageOps.invert(panel))
    truth = expected(profile, year, rows)
    truth["header"].update(version=2, **series_metadata(series))
    assert compare(truth, result) == 0


def test_reject_unknown_or_mismatched_series():
    for name in ["PLANT_A", "surat\n", "", "X" * 256, "plant-b"]:
        with pytest.raises(ValueError, match="series"):
            header(WEATHER, 2025, series=name)


def test_rotation_and_compass_and_header_damage():
    with Image.open(SURAT) as panel:
        with pytest.raises(DecodeError, match="unsupported_file"):
            read(panel.transpose(Image.Transpose.ROTATE_90))
        with pytest.raises(DecodeError, match="invalid_header"):
            read(panel.transpose(Image.Transpose.ROTATE_180))
        panel.paste(STITCHES[0], (61, 85))
        with pytest.raises(DecodeError, match="orientation"):
            read(panel)
        panel.paste(STITCHES[1], (61, 85))
        panel.paste(STITCHES[1], (4139, 1743))
        with pytest.raises(DecodeError, match="invalid_header.*check"):
            read(panel)


def checked(body, context=b""):
    return body + crc_hqx(context + body, 65535).to_bytes(2)


@pytest.mark.parametrize(
    "offset,bad",
    [(4, 3), (5, 2), (8, 1), (9, 2), (12, 0), (13, 0), (16, 0), (17, 2), (18, 3)],
)
def test_bad_schema_or_target_even_with_good_header_crc(offset, bad):
    body = bytearray.fromhex("5a415249020107e902010c08451c73021c0101")
    body[offset] = bad
    with Image.open(SURAT) as panel:
        _sew(panel, 4160, 1792, MEDALLION, checked(body))
        with pytest.raises(DecodeError, match="invalid_header"):
            read(panel)


def test_no_silent_upgrade_to_pilot_weighted_mode_or_change_of_units():
    with SURAT.open("rb") as stream, pytest.raises(DecodeError, match="pilot"):
        read_w1(stream)
    with SURAT.open("rb") as stream:
        report = read_panel(stream)
    report["header"]["fields"][0]["unit"] = "minutes"
    with pytest.raises(ValueError, match="units"):
        report_evidence(report)
    report["header"]["series"] = "plant-a"
    with pytest.raises(ValueError, match="series"):
        report_evidence(report)


def test_same_position_from_another_plant_fails_both_local_checks():
    with (
        Image.open(PANELS / "plant-a-2025.png") as panel,
        Image.open(PANELS / "plant-b-2025.png") as donor,
    ):
        for box in [(128, 192, 256, 320), (4096, 192, 4224, 320)]:
            panel.paste(donor.crop(box), box)
        result = read(panel)
    assert [(i["at"], i["code"]) for i in result["issues"]] == [
        ("2025-01-01", "bad_check"),
        ("month/1", "bad_check"),
    ]
    assert result["evidence"]["2025-01-01"] == ["bad_check"] * 4
    assert "1" not in result["controls"]["month"]


@pytest.mark.parametrize(
    "file,codes,body",
    [
        ("surat", "7d13e83e83e8", "5a415249020107e902010c08451c73021c0101"),
        ("plant-a", "0000000005a1", "5a415249020207e901010c80008000ffff0202"),
        ("plant-a", "001002000000", "5a415249020207e901010c80008000ffff0202"),
    ],
)
def test_bad_codes_and_one_broken_border_are_local(file, codes, body):
    with Image.open(PANELS / f"{file}-2025.png") as panel:
        packet = checked(bytes.fromhex(codes), bytes.fromhex(body) + b"D\x01\x01")
        _sew(panel, 192, 256, MOTIF, packet)
        panel.putpixel((4142, 210), (0, 0, 0))
        report = read(panel)
        assert [(i["at"], i["code"]) for i in report["issues"]] == [
            ("2025-01-01", "invalid_value"),
            ("month/1", "invalid_symbol"),
        ]
        assert "2025-01-01" not in report["rows"]
        assert len(report["rows"]) == 364
        assert len(report["controls"]["day"]) == 31
        assert len(report["controls"]["month"]) == 11


@pytest.mark.parametrize("x,y,wrong", [(192, 256, 1), (3776, 384, 0)])
def test_wrong_gregorian_marker_is_fatal(x, y, wrong):
    with Image.open(SURAT) as panel:
        panel.paste(STITCHES[wrong], (x - 3, y - 3))
        with pytest.raises(DecodeError, match="invalid_date"):
            read(panel)


def test_exact_stitch_contrast_threshold():
    for slope, stitch in enumerate(STITCHES):
        for level in (96, 95):
            window = stitch.point(lambda x, level=level: level if x > 100 else 0)
            if level == 96:
                assert bit(window.load(), 3, 3) == slope
            else:
                with pytest.raises(DecodeError, match="invalid_symbol"):
                    bit(window.load(), 3, 3)


@pytest.mark.parametrize(
    "axis,index,first,last",
    [
        ("month", 1, (126915, 31), (0, 0)),
        ("month", 1, (-1, 1), (0, 0)),
        ("month", 1, (0, 0), (44641, 31)),
        ("month", 1, (0, 32), (0, 0)),
        ("month", 2, (0, 29), (0, 0)),
        ("day", 31, (0, 8), (0, 0)),
        ("day", 1, (1, 0), (0, 0)),
        ("year", 0, (0, 0), (0, 0)),
    ],
)
def test_border_writer_respects_calendar_and_field_bounds(axis, index, first, last):
    with pytest.raises(ValueError):
        border_bytes(
            header(FACTORY, 2025, series="plant-b"),
            axis,
            index,
            (first, (0, 0), (0, 0), last),
        )


def test_basic_31_versus_four_keeps_no_other_clue():
    a, b = completions()
    assert any(a[d] != b[d] for d in HOLES)

    def weave(rows):
        return render(WEATHER, 2025, rows.items(), "lagoon", series="synthetic-weather")

    with (
        weave(a) as left,
        weave(b) as right,
        erase(left, HOLES) as first,
        erase(right, HOLES) as second,
    ):
        assert ImageChops.difference(first, second).getbbox() is None
        unknown = recover_report(read(first))
        assert all(f.state == "unresolved" for d in HOLES for f in unknown[d])
        with erase(left, JULY) as july:
            found = recover_report(read(july))
            for day in JULY:
                assert all(f.state == "recovered" for f in found[day])
                assert tuple(f.value for f in found[day]) == a[day]
