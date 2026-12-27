"""Spot checks on the specified pixel windows. No general image reader."""

from binascii import crc_hqx
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from zarisql.contract import FACTORY, WEATHER
from zarisql.datasets import read_records
from zarisql.weave import MEDALLION, MOTIF, render

DATA = Path(__file__).resolve().parents[1] / "data"


def source(profile, year):
    return read_records(DATA / f"synthetic_{profile}_{year}.csv", profile)


@pytest.fixture(scope="module", params=[(WEATHER, "lagoon"), (FACTORY, "lac")])
def panel(request):
    profile, palette = request.param
    return profile, render(profile, 2025, source(profile, 2025), palette)


def assert_stitch(pixels, x, y, bit):
    # Expect the exact two sloped shapes even after discarding all color.
    for j in range(-3, 4):
        for i in range(-3, 4):
            ink = max(abs(i), abs(j)) <= 2 and abs(i + j if bit else i - j) <= 1
            assert (pixels[x + i, y + j] >= 128) == ink, (x, y, bit, i, j)


def assert_day(image, x, y, codes, check):
    pixels = image.convert("L").load()
    assert_stitch(pixels, x, y, 0)
    north = [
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
    ]
    corners = [(23, -31), (31, -31), (23, -23), (31, -23)]
    for field, code in enumerate(codes):
        for k, (dx, dy) in enumerate(north):
            assert_stitch(pixels, x + dx, y + dy, (code >> (11 - k)) & 1)
        for k, (dx, dy) in enumerate(corners):
            assert_stitch(pixels, x + dx, y + dy, (check >> (15 - 4 * field - k)) & 1)
        north = [(-b, a) for a, b in north]
        corners = [(-b, a) for a, b in corners]


def assert_block(pixels, x, y, bits):
    i = 0
    for row, width in enumerate([6, 8, 10, 12, 14, 16, 18, 18, 16, 14, 12, 10, 8, 6]):
        left = x - 7 * (width // 2) + 3
        for col in range(width):
            assert_stitch(pixels, left + 7 * col, y - 46 + row * 7, int(bits[i]))
            i += 1
    assert i == len(bits) == 168


def test_profile_header_and_two_border_groups_in_pixels(panel):
    profile, image = panel
    pixels = image.convert("L").load()
    if profile == WEATHER:
        meta = b"ZARI" + bytes.fromhex("010107e901010c0111021103110411")
        month = [(8400, 30), (8725, 31), (8675, 31), (8674, 31)]
        day = [(2201, 7), (2160, 7), (2174, 7), (2210, 7)]
    else:
        meta = b"ZARI" + bytes.fromhex("010207e901010c0520062007200830")
        month = [(36198, 30), (36884, 31), (535, 31), (7276, 31)]
        day = [(8771, 7), (8530, 7), (89, 7), (1693, 7)]
    header = f"{int.from_bytes(meta):0152b}{crc_hqx(meta, 65535):016b}"
    assert_block(pixels, 4160, 1792, header)
    for x, y, tag, values in [
        (4160, 256, b"M\x01", month),
        (4032, 1792, b"C\x1f", day),
    ]:
        body = "".join(f"{total:032b}{count:05b}" for total, count in values) + "0000"
        crc = crc_hqx(meta + tag + int(body, 2).to_bytes(19), 65535)
        assert_block(pixels, x, y, body + f"{crc:016b}")


def test_january_ninth_null_payload_and_local_check(panel):
    profile, image = panel
    if profile == WEATHER:
        meta = b"ZARI" + bytes.fromhex("010107e901010c0111021103110411")
        codes = (4095, 1302, 1339, 1296)
    else:
        meta = b"ZARI" + bytes.fromhex("010207e901010c0520062007200830")
        codes = (4095, 1783, 15, 68)
    data = bytes.fromhex("".join(f"{code:03x}" for code in codes))
    assert_day(image, 1216, 256, codes, crc_hqx(meta + b"D\x01\x09" + data, 65535))
    assert_stitch(image.convert("L").load(), 3776, 384, 1)  # Feb 29 is padding.


@pytest.mark.parametrize("palette", ["lagoon", "lac"])
def test_leap_day_has_four_petals_but_february_30_does_not(palette):
    image = render(WEATHER, 2024, source(WEATHER, 2024), palette)
    meta = b"ZARI" + bytes.fromhex("010107e801010c0111021103110411")
    data = bytes.fromhex("4ea4f15144f6")
    assert_day(
        image,
        3776,
        384,
        (1258, 1265, 1300, 1270),
        crc_hqx(meta + b"D\x02\x1d" + data, 65535),
    )
    assert_stitch(image.convert("L").load(), 3904, 384, 1)


def test_data_change_reaches_only_its_tile_and_two_controls(panel):
    profile, original = panel
    records = list(source(profile, 2025))
    day, values = records[0]
    records[0] = day, (values[0] + 1, *values[1:])
    updated = render(profile, 2025, records, "lagoon" if profile == WEATHER else "lac")
    diff = ImageChops.difference(original, updated)
    for x, y in [(128, 192), (4096, 192), (128, 1728)]:
        box = (x, y, x + 128, y + 128)
        assert diff.crop(box).getbbox()
        diff.paste(0, box)
    assert diff.getbbox() is None


def test_palette_changes_cloth_and_pallu_without_touching_stitch_geometry():
    images = [
        render(WEATHER, 2025, source(WEATHER, 2025), p) for p in ("lagoon", "lac")
    ]
    diff = ImageChops.difference(*images)
    assert diff.crop((128, 192, 4096, 1728)).getbbox()
    assert diff.crop((4224, 192, 4992, 1728)).getbbox()
    for x, y in [(192, 256), (192, 207), (215, 225), (4163, 1746)]:
        assert not diff.crop((x - 3, y - 3, x + 4, y + 4)).getbbox()
    for row in range(13):
        for column in range(32):
            center = (192 + column * 128, 256 + row * 128)
            offsets = MEDALLION if row == 12 or column == 31 else [(0, 0), *MOTIF]
            for dx, dy in offsets:
                x, y = center[0] + dx, center[1] + dy
                assert not diff.crop((x - 3, y - 3, x + 4, y + 4)).getbbox()


@pytest.mark.parametrize("anchors", [[(0, 0), *MOTIF], MEDALLION])
def test_stitch_windows_are_disjoint_and_fit_one_tile(anchors):
    pixels = set()
    for x, y in anchors:
        for i in range(x - 3, x + 4):
            for j in range(y - 3, y + 4):
                assert -64 <= i < 64 and -64 <= j < 64
                assert (i, j) not in pixels
                pixels.add((i, j))


@pytest.mark.parametrize(
    ("profile", "values", "codes", "crc"),
    [
        (WEATHER, (-1000, -1, 0, 1000), (0, 999, 1000, 2000), 0x64A9),
        (FACTORY, (4094, 0, None, 1440), (4094, 0, 4095, 1440), 0x5189),
    ],
)
def test_specification_boundary_vectors_in_pixels(profile, values, codes, crc):
    records = list(source(profile, 2025))
    records[31] = (records[31][0], values)
    image = render(profile, 2025, records, "lagoon")
    assert_day(image, 192, 384, codes, crc)


def test_single_tile_removal_destroys_local_check_and_preserves_its_neighbors(panel):
    _, image = panel
    masked = image.copy()
    masked.paste((20, 20, 20), (128, 192, 256, 320))
    assert ImageChops.difference(image, masked).getbbox() == (128, 192, 256, 320)
    assert masked.crop((128, 192, 256, 320)).getcolors() == [(128**2, (20, 20, 20))]
    assert_stitch(masked.convert("L").load(), 320, 256, 0)


@pytest.mark.parametrize(
    ("filename", "x", "y", "codes", "check"),
    [
        ("surat-2025", 192, 256, (1302, 1296, 1256, 1299), 0xD494),
        ("surat-2025", 1216, 256, (4095, 1302, 1339, 1296), 0x1365),
        ("surat-2024", 3776, 384, (1258, 1265, 1300, 1270), 0xFF8B),
        ("factory-2025", 704, 256, (0, 0, 0, 1440), 0xEB2B),
    ],
)
def test_worked_examples_on_saved_panels(filename, x, y, codes, check):
    with Image.open(DATA.parent / "artwork" / f"{filename}.png") as panel:
        assert_day(panel, x, y, codes, check)
