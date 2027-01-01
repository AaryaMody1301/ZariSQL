"""Visible stitch packets. Checks bind only the evidence in their own block."""

from binascii import crc_hqx
from calendar import monthrange
from datetime import date
from struct import pack

from .contract import (
    BITS_PER_FIELD,
    FACTORY,
    FIELDS,
    NULL_CODE,
    SERIES,
    WEATHER,
    Total,
    Values,
    field_bounds,
    validate_values,
)

# Each descriptor is a field ID followed by a unit and decimal scale byte.
_PROFILES = {
    WEATHER: (1, bytes.fromhex("01 11 02 11 03 11 04 11")),
    FACTORY: (2, bytes.fromhex("05 20 06 20 07 20 08 30")),
}


def _checked(data: bytes, context: bytes = b"") -> bytes:
    return data + pack(">H", crc_hqx(context + data, 0xFFFF))


def header(
    profile: str, year: int, *, series: str | None = None, reinforced: bool = False
) -> bytes:
    """Explicit series select layout 2. Preserve the pilot's exact default bytes."""
    if profile not in _PROFILES or type(year) is not int or not 1 <= year <= 9999:
        raise ValueError("unsupported profile or year")
    if reinforced and series is None:
        raise ValueError("reinforcement requires layout 2")
    ident, fields = _PROFILES[profile]
    version, origin = 1, 1
    if series is not None:
        spec = SERIES.get(series)
        if spec is None or spec.profile != profile:
            raise ValueError("unsupported series for this profile")
        version, origin = 2, spec.origin
        fields = pack(">hhHBB", *spec.target, spec.site, spec.source)
    prefix = pack(
        ">4sBBHBBB",
        b"ZARI",
        version,
        ident,
        year,
        origin,
        2 if reinforced else 1,
        BITS_PER_FIELD,
    )
    return _checked(prefix + fields)


def day_bytes(
    profile: str,
    day: date,
    values: Values,
    *,
    series: str | None = None,
    reinforced: bool = False,
) -> bytes:
    """Pack four 12-bit petals and a local check in clockwise order."""
    meta = header(profile, day.year, series=series, reinforced=reinforced)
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
    if len(meta) != 21 or meta[5] not in (1, 2) or type(index) is not int:
        raise ValueError("invalid control header or index")
    year = int.from_bytes(meta[6:8])
    profile = WEATHER if meta[5] == 1 else FACTORY
    if axis == "month" and 1 <= index <= 12:
        tag, capacity = b"M", monthrange(year, index)[1]
    elif axis == "day" and 1 <= index <= 31:
        tag = b"C"
        capacity = sum(monthrange(year, m)[1] >= index for m in range(1, 13))
    else:
        raise ValueError("invalid control axis or index")
    if len(pairs) != 4:
        raise ValueError("expected four pairs per border block")
    word = 0
    for field, (total, count) in zip(FIELDS[profile], pairs, strict=True):
        if type(count) is not int or not 0 <= count <= capacity:
            raise ValueError("count exceeds group capacity")
        low, high = field_bounds(profile, field)
        if type(total) is not int or not low * count <= total <= high * count:
            raise ValueError("sum outside control bounds")
        signed = total.to_bytes(4, signed=True)
        word = (word << 32) | int.from_bytes(signed)
        word = (word << 5) | count
    return _checked((word << 4).to_bytes(19), meta[:-2] + tag + bytes([index]))


def weighted_bytes(meta: bytes, month: int, row) -> bytes:
    """Pack signed 22-bit moments and unsigned 9-bit position sums."""
    from .contract import Slot

    if meta[4] != 2 or meta[9] != 2 or not 1 <= month <= 12:
        raise ValueError("expected a reinforced month")
    year = int.from_bytes(meta[6:8])
    profile = WEATHER if meta[5] == 1 else FACTORY
    length = monthrange(year, month)[1]
    if len(row) != 31 or any(cell is not Slot.NON_DATE for cell in row[length:]):
        raise ValueError("invalid month shape")
    for d, cell in enumerate(row[:length], 1):
        validate_values(profile, date(year, month, d), cell)
    word = 0
    for column in zip(*row[:length], strict=True):
        known = [(d, v) for d, v in enumerate(column, 1) if v is not None]
        total = sum(d * v for d, v in known)
        validity = sum(d for d, v in known)
        if not -(1 << 21) <= total < 1 << 21 or not 0 <= validity <= 496:
            raise ValueError("weighted control overflow")
        word = (word << 31) | ((total & 0x3FFFFF) << 9) | validity
    return _checked(b"W1" + bytes([month]) + (word << 4).to_bytes(16), meta[:-2])
