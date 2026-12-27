"""Version 1 stitch payloads. Checks bind only the evidence in their own block."""

from binascii import crc_hqx
from datetime import date
from struct import pack

from .contract import (
    BITS_PER_FIELD,
    FACTORY,
    NULL_CODE,
    WEATHER,
    Total,
    Values,
    validate_values,
)

# Each descriptor is a field ID followed by a unit and decimal scale byte.
_PROFILES = {
    WEATHER: (1, bytes.fromhex("01 11 02 11 03 11 04 11")),
    FACTORY: (2, bytes.fromhex("05 20 06 20 07 20 08 30")),
}


def _checked(data: bytes, context: bytes = b"") -> bytes:
    return data + pack(">H", crc_hqx(context + data, 0xFFFF))


def header(profile: str, year: int) -> bytes:
    """Synthetic origin, basic protection, four fields. See docs/FORMAT.md."""
    if profile not in _PROFILES or not 1 <= year <= 9999:
        raise ValueError("unsupported profile or year")
    ident, fields = _PROFILES[profile]
    prefix = pack(">4sBBHBBB", b"ZARI", 1, ident, year, 1, 1, BITS_PER_FIELD)
    return _checked(prefix + fields)


def day_bytes(profile: str, day: date, values: Values) -> bytes:
    """Pack four 12-bit petals and a local check in clockwise order."""
    meta = header(profile, day.year)
    validate_values(profile, day, values)
    offset = 1000 if profile == WEATHER else 0
    word = 0
    for value in values:
        code = NULL_CODE if value is None else value + offset
        word = (word << BITS_PER_FIELD) | code
    context = meta[:-2] + b"D" + bytes([day.month, day.day])
    return _checked(word.to_bytes(6), context)


def border_bytes(meta: bytes, axis: str, index: int, pairs: tuple[Total, ...]) -> bytes:
    """Pack four signed sums and counts, four alignment bits and an axis check."""
    tag = {"month": b"M", "day": b"C"}[axis]
    if len(pairs) != 4:
        raise ValueError("expected four pairs per border block")
    word = 0
    for total, count in pairs:
        if not 0 <= count <= 31:
            raise ValueError("count exceeds five bits")
        signed = total.to_bytes(4, signed=True)
        word = (word << 32) | int.from_bytes(signed)
        word = (word << 5) | count
    return _checked((word << 4).to_bytes(19), meta[:-2] + tag + bytes([index]))
