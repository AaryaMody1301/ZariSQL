"""Reader tests use the published geometry and the three saved RGB panels."""

import json
import subprocess
import sys
from binascii import crc32, crc_hqx
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageOps

from zarisql.decode import DecodeError, read_panel

ART = Path(__file__).resolve().parents[1] / "artwork"
WEATHER = ART / "surat-2025.png"
LEAP = ART / "surat-2024.png"
FACTORY = ART / "factory-2025.png"


def read(path):
    with path.open("rb") as stream:
        return read_panel(stream)


def from_pixels(image):
    stream = BytesIO()
    image.save(stream, format="PNG", compress_level=1)
    stream.seek(0)
    return read_panel(stream)


def test_second_file_in_one_process_replaces_header_dates_nulls_and_controls():
    first = read(LEAP)
    second = read(FACTORY)
    assert first["status"] == second["status"] == "ok"
    assert first["header"]["profile"] == "surat_weather"
    assert first["header"]["fields"][0] == {
        "name": "forecast_24h_tenths_c",
        "unit": "°C",
        "scale": 1,
    }
    assert len(first["rows"]) == 366
    assert first["rows"]["2024-02-29"] == [258, 265, 300, 270]
    assert second["header"]["profile"] == "manufacturing"
    assert second["header"]["fields"][-1] == {
        "name": "downtime_minutes",
        "unit": "minutes",
        "scale": 0,
    }
    assert len(second["rows"]) == 365
    assert "2025-02-29" not in second["evidence"]
    assert second["rows"]["2025-01-05"] == [0, 0, 0, 1440]
    assert second["rows"]["2025-01-09"] == [None, 1783, 15, 68]
    assert second["evidence"]["2025-01-09"] == [
        "source_null",
        "value",
        "value",
        "value",
    ]
    assert second["controls"]["month"]["1"][0] == [36198, 30]
    assert second["controls"]["day"]["31"][3] == [1693, 7]
    assert first["rows"]["2024-02-29"] == [258, 265, 300, 270]


def test_no_filename_or_palette_needed():
    with Image.open(WEATHER) as panel:
        result = from_pixels(ImageOps.invert(panel))
    assert result == read(WEATHER)


@pytest.mark.parametrize(
    "damage", ["short", "extra", "crc", "ancillary", "wide", "huge", "rgba"]
)
def test_reject_bad_container_before_raster_allocation(monkeypatch, damage):
    raw = bytearray(WEATHER.read_bytes())
    if damage == "short":
        del raw[-20:]
    elif damage == "extra":
        raw.extend(b"hidden")
    elif damage == "crc":
        raw[63] ^= 1
    elif damage == "ancillary":
        part = b"tEXtdata\x00answer"
        raw[33:33] = (len(part) - 4).to_bytes(4) + part + crc32(part).to_bytes(4)
    else:
        if damage == "rgba":
            raw[25] = 6
        else:
            raw[16:20] = (5121 if damage == "wide" else 2**31 - 1).to_bytes(4)
        raw[29:33] = crc32(raw[12:29]).to_bytes(4)

    def unexpected(*args, **kwargs):
        pytest.fail("Pillow should not be invoked for this container")

    monkeypatch.setattr(Image, "open", unexpected)
    with pytest.raises(DecodeError, match="unsupported_file"):
        read_panel(BytesIO(raw))


def test_bounds_read_on_oversized_stream():
    class Oversized:
        def read(self, size=-1):
            assert 0 < size <= (32 << 20) + 1
            return b"\x00" * size

    with pytest.raises(DecodeError, match="unsupported_file"):
        read_panel(Oversized())


@pytest.mark.parametrize(
    "alteration", ["missing-trailer", "extra-data", "corrupt-stream"]
)
def test_invalid_compressed_data_with_valid_chunk_crc_is_rejected(alteration):
    raw = WEATHER.read_bytes()
    start = 33
    payload = bytearray()
    while raw[start + 4 : start + 8] == b"IDAT":
        size = int.from_bytes(raw[start : start + 4])
        payload.extend(raw[start + 8 : start + 8 + size])
        start += 12 + size
    if alteration == "missing-trailer":
        del payload[-4:]
    elif alteration == "extra-data":
        payload.extend(b"trailing-data")
    else:
        payload[-1] ^= 1
    part = b"IDAT" + payload
    data = (
        raw[:33]
        + len(payload).to_bytes(4)
        + part
        + crc32(part).to_bytes(4)
        + raw[start:]
    )
    with pytest.raises(DecodeError, match="unsupported_file"):
        read_panel(BytesIO(data))


def test_bad_input_cli_has_safe_diagnostic(tmp_path):
    path = tmp_path / "panel.png"
    path.write_bytes(b"not an image")
    result = subprocess.run(
        [sys.executable, "-m", "zarisql.decode", str(path)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert not result.stdout
    assert "Traceback" not in result.stderr
    assert json.loads(result.stderr)["code"] == "unsupported_file"


@pytest.mark.parametrize("mode", ["mirror", "flip", "rotate"])
def test_header_requires_original_orientation(mode):
    with Image.open(WEATHER) as panel:
        image = {
            "mirror": ImageOps.mirror,
            "flip": ImageOps.flip,
            "rotate": lambda p: p.rotate(180),
        }[mode](panel)
        with pytest.raises(DecodeError, match="invalid_header"):
            from_pixels(image)


def window(x, y):
    return x - 3, y - 3, x + 4, y + 4


def flip_bit(panel, x, y):
    # A reflected stitch still has a valid shape.
    panel.paste(ImageOps.mirror(panel.crop(window(x, y))), window(x, y))


def write_medallion(panel, y, body, context=b""):
    # Copy intact 0 and 1 windows from a flower and a padding tile.
    tiles = [panel.crop(window(192, 256)), panel.crop(window(3904, 384))]
    bits = iter(f"{int.from_bytes(body):0152b}{crc_hqx(context + body, 65535):016b}")
    for i, width in enumerate((6, 8, 10, 12, 14, 16, 18, 18, 16, 14, 12, 10, 8, 6)):
        for j in range(width):
            panel.paste(
                tiles[int(next(bits))],
                window(4163 + 7 * (j - width // 2), y - 46 + 7 * i),
            )


META = bytes.fromhex("5A 41 52 49 01 01 07 E9 01 01 0C 01 11 02 11 03 11 04 11")


@pytest.mark.parametrize(
    ("offset", "value"),
    [(0, 0), (4, 2), (5, 3), (6, 255), (8, 0), (9, 2), (10, 11), (11, 4), (12, 16)],
)
def test_unknown_header_even_with_correct_check(offset, value):
    broken = bytearray(META)
    broken[offset] = value
    with Image.open(WEATHER) as image:
        write_medallion(image, 1792, broken)
        with pytest.raises(DecodeError, match="invalid_header"):
            from_pixels(image)


def test_header_check_precedes_interpretation():
    with Image.open(WEATHER) as image:
        flip_bit(image, 4142, 1746)
        with pytest.raises(DecodeError, match="invalid_header.*check"):
            from_pixels(image)


@pytest.mark.parametrize(("x", "y"), [(192, 256), (3776, 384), (4032, 640)])
def test_date_marker_must_agree_with_calendar(x, y):
    with Image.open(WEATHER) as image:
        flip_bit(image, x, y)
        with pytest.raises(DecodeError, match="invalid_date"):
            from_pixels(image)


def test_erased_broken_and_failed_flower_never_become_source_nulls(tmp_path):
    file = tmp_path / "anonymous.png"
    with Image.open(WEATHER) as image:
        image.paste((150, 150, 150), (128, 192, 256, 320))
        image.putpixel((320 - 3, 207 - 3), (10, 11, 12))  # one background pixel
        flip_bit(image, 448, 207)
        image.save(file)
    run = subprocess.run(
        [sys.executable, "-m", "zarisql.decode", str(file)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 1
    report = json.loads(run.stdout)
    assert report["status"] == "damaged"
    for day, code in enumerate(["erased", "invalid_symbol", "bad_check"], 1):
        stamp = f"2025-01-0{day}"
        assert stamp not in report["rows"]
        assert report["evidence"][stamp] == [code] * 4
        assert any(i["at"] == stamp and i["code"] == code for i in report["issues"])
    assert report["evidence"]["2025-01-09"][0] == "source_null"
    assert len(report["rows"]) == 362
    assert report["controls"]["month"]["1"][0] == [8400, 30]


@pytest.mark.parametrize(
    "damage", ["padding", "sum", "count", "mismatch", "check", "geometry"]
)
def test_unusable_control_does_not_invalidate_other_blocks(damage):
    with Image.open(WEATHER) as image:
        body = bytearray.fromhex(
            "00 00 20 D0 F0 00 01 10 AF C0 00 08 78 FE 00 00 43 C5 F0"
        )
        if damage == "padding":
            body[-1] |= 1
        if damage == "sum":
            body[0] = 0x7F
        if damage == "count":
            body[4] = 0
        if damage == "mismatch":
            body[3] += 1
        write_medallion(image, 256, body, META + b"M\x01")
        if damage == "check":
            flip_bit(image, 4142, 210)
        if damage == "geometry":
            image.paste((0, 0, 0), window(4142, 210))
        result = from_pixels(image)
    assert result["status"] == "damaged"
    assert result["issues"][0]["at"] == "month/1"
    assert "1" not in result["controls"]["month"]
    assert len(result["controls"]["day"]) == 31
    assert len(result["rows"]) == 365


@pytest.mark.parametrize(
    ("file", "header", "codes"),
    [
        (WEATHER, META, (2001, 0, 1000, 4095)),
        (WEATHER, META, (0, 4094, 0, 0)),
        (
            FACTORY,
            bytes.fromhex("5a415249010207e901010c0520062007200830"),
            (1, 0, 0, 1441),
        ),
        (
            FACTORY,
            bytes.fromhex("5a415249010207e901010c0520062007200830"),
            (5, 4095, 6, 1),
        ),
    ],
)
def test_impossible_codes_rejected_despite_correct_local_check(file, header, codes):
    with Image.open(file) as image:
        bits = "".join(f"{value:012b}" for value in codes)
        check = crc_hqx(header + b"D\x01\x01" + int(bits, 2).to_bytes(6), 65535)
        tiles = [image.crop(window(192, 256)), image.crop(window(3904, 384))]
        for points, payload in [
            (
                [
                    (0, -49),
                    (-4, -42),
                    (4, -42),
                    (-8, -35),
                    (0, -35),
                    (8, -35),
                    (-8, -28),
                    (0, -28),
                    (8, -28),
                    (-4, -21),
                    (4, -21),
                    (0, -14),
                ],
                bits,
            ),
            ([(23, -31), (31, -31), (23, -23), (31, -23)], f"{check:016b}"),
        ]:
            source = iter(payload)
            for _ in range(4):
                for dx, dy in points:
                    image.paste(tiles[int(next(source))], window(192 + dx, 256 + dy))
                points = [(-y, x) for x, y in points]
        report = from_pixels(image)
    assert report["status"] == "damaged"
    assert report["evidence"]["2025-01-01"] == ["invalid_value"] * 4
    assert "2025-01-01" not in report["rows"]
