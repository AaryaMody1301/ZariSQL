"""Fixed vectors for the Day 2 encoder, independent of drawing and color."""

import struct
from binascii import crc_hqx
from datetime import date

import pytest

from zarisql.contract import FACTORY, WEATHER, Total
from zarisql.stitches import border_bytes, day_bytes, header


@pytest.mark.parametrize(
    ("profile", "values", "expected"),
    [
        (WEATHER, (-1000, -1, 0, 1000), "0003e73e87d0"),
        (WEATHER, (None, 0, -1000, None), "fff3e8000fff"),
        (FACTORY, (4094, 0, None, 1440), "ffe000fff5a0"),
        (FACTORY, (0, 0, 0, 0), "000000000000"),
    ],
)
def test_petals_and_check_are_bound_to_date(profile, values, expected):
    meta = header(profile, 2025)
    packet = day_bytes(profile, date(2025, 2, 1), values)
    assert packet[:6] == bytes.fromhex(expected)
    assert len(packet) == 8
    assert int.from_bytes(packet[6:]) == crc_hqx(
        meta[:19] + b"D\x02\x01" + bytes.fromhex(expected), 0xFFFF
    )
    assert packet[6:] != day_bytes(profile, date(2025, 2, 2), values)[6:]


@pytest.mark.parametrize(
    ("profile", "values"),
    [
        (FACTORY, (4095, 0, 0, 0)),
        (FACTORY, (0, 0, 0, 1441)),
        (FACTORY, (-1, 0, 0, 0)),
        (WEATHER, (-1001, 0, 0, 0)),
        (WEATHER, (0, 0, 1001, 0)),
        (WEATHER, (0, 0, 0, 4095)),
        (WEATHER, (0, False, 10, 1)),
    ],
)
def test_invalid_values_cannot_wrap_or_turn_into_nulls(profile, values):
    with pytest.raises(ValueError):
        day_bytes(profile, date(2025, 2, 1), values)


@pytest.mark.parametrize(
    ("profile", "year", "payload"),
    [
        (WEATHER, 2024, b"ZARI" + bytes.fromhex("010107e801010c0111021103110411")),
        (FACTORY, 2025, b"ZARI" + bytes.fromhex("010207e901010c0520062007200830")),
    ],
)
def test_header_carries_order_units_scale_origin_policy_and_own_check(
    profile, year, payload
):
    assert header(profile, year) == payload + struct.pack(">H", crc_hqx(payload, 65535))


def test_signed_controls_have_zero_padding_and_axis_specific_check():
    meta = header(WEATHER, 2024)
    pairs = (Total(-31000, 31), Total(0, 0), Total(7, 1), Total(31000, 31))
    packet = border_bytes(meta, "month", 1, pairs)
    bits = "".join(f"{byte:08b}" for byte in packet[:19])
    assert bits == (
        "11111111111111111000011011101000"
        "11111"
        "00000000000000000000000000000000"
        "00000"
        "00000000000000000000000000000111"
        "00001"
        "00000000000000000111100100011000"
        "11111"
        "0000"
    )
    assert int.from_bytes(packet[19:]) == crc_hqx(
        meta[:19] + b"M\x01" + packet[:19], 65535
    )
    small = (Total(0, 1),) * 4
    assert (
        border_bytes(meta, "day", 1, small)[19:]
        != border_bytes(meta, "month", 1, small)[19:]
    )
