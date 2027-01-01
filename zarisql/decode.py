"""Read one layout 1 or 2 PNG from its visible stitches alone."""

import json
import sys
from calendar import monthrange
from datetime import date
from typing import BinaryIO

from .contract import (
    FACTORY,
    FIELDS,
    NULL_CODE,
    SERIES,
    WEATHER,
    field_bounds,
    series_metadata,
    validate_values,
)
from .pixels import BORDER, FLOWER, DecodeError, bit, checked, load_panel

# Public field IDs and packed unit/scale descriptors, in clockwise order.
_DESCRIPTORS = {
    1: (WEATHER, bytes.fromhex("0111 0211 0311 0411")),
    2: (FACTORY, bytes.fromhex("0520 0620 0720 0830")),
}
_UNITS = {1: "°C", 2: "units", 3: "minutes"}


def _identity(pixels, body, profile):
    # Top-left compass, clockwise from north. No text recognition or palette lookup.
    compass = (
        (64, 88),
        (92, 100),
        (104, 128),
        (92, 156),
        (64, 168),
        (36, 156),
        (24, 128),
        (36, 100),
    )
    try:
        mark = [bit(pixels, x, y) for x, y in compass]
    except DecodeError as exc:
        raise DecodeError("invalid_header", "unreadable orientation mark") from exc
    if mark != [1, 1, 0, 1, 0, 0, 1, body[9] - 1]:
        raise DecodeError("invalid_header", "wrong orientation mark")
    target = (
        int.from_bytes(body[11:13], signed=True),
        int.from_bytes(body[13:15], signed=True),
        int.from_bytes(body[15:17]),
    )
    for name, spec in SERIES.items():
        if spec == (profile, body[8], body[17], body[18]) and target == spec.target:
            return series_metadata(name)
    raise DecodeError("invalid_header", "unsupported origin, location, time or source")


def _header(pixels) -> tuple[bytes, dict]:
    try:
        body = checked(pixels, 4160, 1792, BORDER)
    except DecodeError as exc:
        raise DecodeError(
            "invalid_header", f"check orientation or header damage ({exc})"
        ) from exc
    year = int.from_bytes(body[6:8])
    if (
        body[:4] != b"ZARI"
        or body[4] not in (1, 2)
        or body[5] not in _DESCRIPTORS
        or not 1 <= year <= 9999
        or body[10] != 12
        or body[9] not in ((1, 2) if body[4] == 2 else (1,))
    ):
        raise DecodeError(
            "invalid_header", "unsupported signature, flags, profile, year or bit width"
        )
    profile, required = _DESCRIPTORS[body[5]]
    if body[4] == 1:
        if body[8] != 1 or body[11:] != required:
            raise DecodeError(
                "invalid_header", "wrong origin, field order, unit or scale"
            )
        identity = {"origin": "synthetic"}
    else:
        identity = _identity(pixels, body, profile)
    fields = [
        {"name": field, "unit": _UNITS[unit >> 4], "scale": unit & 15}
        for field, unit in zip(FIELDS[profile], required[1::2], strict=True)
    ]
    return body, {
        "profile": profile,
        "version": body[4],
        "year": year,
        "fields": fields,
        **identity,
        "protection": "reinforced" if body[9] == 2 else "basic",
        "bits": body[10],
    }


def _flower(image, pixels, x, y, header, profile, day):
    # A solid tile cannot have a valid marker. Inspect all pixels in this
    # case so a damaged centre alone never qualifies as a deliberate erasure.
    try:
        marker = bit(pixels, x, y)
    except DecodeError as exc:
        if image.crop((x - 64, y - 64, x + 64, y + 64)).getcolors(1):
            raise DecodeError("erased", "uniform tile, including its check") from exc
        raise
    if marker:
        raise DecodeError("invalid_date", f"unexpected padding on {day}")
    context = header + bytes((ord("D"), day.month, day.day))
    word = int.from_bytes(checked(pixels, x, y, FLOWER, context))
    codes = [(word >> shift) & 0xFFF for shift in (36, 24, 12, 0)]
    bias = 1000 if profile == WEATHER else 0
    values = tuple(None if v == NULL_CODE else v - bias for v in codes)
    try:
        validate_values(profile, day, values)
    except ValueError as exc:
        raise DecodeError("invalid_value", str(exc)) from exc
    return list(values)


def _control(body: bytes, profile: str, group: list) -> tuple[list, str | None]:
    """Keep a checked disagreement distinct from an unreadable block."""
    word = int.from_bytes(body)
    if word & 15:
        raise DecodeError("invalid_control", "nonzero alignment bits")
    pairs = []
    missing = group.count(None)
    mismatch = None
    for i, field in enumerate(FIELDS[profile]):
        pair = word >> (4 + 37 * (3 - i))
        count = pair & 31
        total = (pair >> 5) & 0xFFFFFFFF
        if total >= 1 << 31:
            total -= 1 << 32
        low, high = field_bounds(profile, field)
        if count > len(group) or not low * count <= total <= high * count:
            raise DecodeError("invalid_control", f"{field} sum or count outside bounds")
        known = [row[i] for row in group if row is not None and row[i] is not None]
        if not missing and (sum(known), len(known)) != (total, count):
            mismatch = mismatch or f"{field} disagrees with intact cells"
        pairs.append([total, count])
    return pairs, mismatch


def read_weighted(body, profile, length, month):
    if body[:3] != b"W1" + bytes([month]) or body[-1] & 15:
        raise DecodeError("invalid_control", "invalid W1 tag, month or alignment")
    word = int.from_bytes(body[3:]) >> 4
    pairs = []
    for i, field in enumerate(FIELDS[profile]):
        raw = word >> (31 * (3 - i))
        validity = raw & 511
        total = (raw >> 9) & 0x3FFFFF
        if total >= 1 << 21:
            total -= 1 << 22
        low, high = field_bounds(profile, field)
        if (
            validity > length * (length + 1) // 2
            or not low * validity <= total <= high * validity
        ):
            raise DecodeError("invalid_control", "weighted pair outside bounds")
        pairs.append([total, validity])
    return pairs


def read_panel(source: BinaryIO) -> dict:
    """Return only checked rows. Missing evidence never becomes a field null."""
    with load_panel(source) as image:
        pixels = image.load()
        header, meta = _header(pixels)
        profile, year = meta["profile"], meta["year"]
        rows, evidence, issues = {}, {}, []
        groups = {"month": {}, "day": {}}
        for m in range(1, 13):
            length = monthrange(year, m)[1]
            y = 256 + 128 * (m - 1)
            for d in range(1, 32):
                x = 192 + 128 * (d - 1)
                if d > length:
                    if bit(pixels, x, y) != 1:
                        raise DecodeError(
                            "invalid_date", f"flower on {year:04}-{m:02}-{d:02}"
                        )
                    continue
                day = date(year, m, d)
                stamp = day.isoformat()
                try:
                    values = _flower(image, pixels, x, y, header, profile, day)
                except DecodeError as exc:
                    if exc.code == "invalid_date":
                        raise
                    issues.append({"at": stamp, "code": exc.code, "detail": exc.detail})
                    evidence[stamp] = [exc.code] * 4
                    values = None
                else:
                    rows[stamp] = values
                    evidence[stamp] = [
                        "source_null" if v is None else "value" for v in values
                    ]
                groups["month"].setdefault(m, []).append(values)
                groups["day"].setdefault(d, []).append(values)

        controls = {"month": {}, "day": {}}
        for axis, blocks in groups.items():
            for index, group in blocks.items():
                offset = 128 * (index - 1)
                if axis == "month":
                    x, y, tag = 4160, 256 + offset, b"M"
                else:
                    x, y, tag = 192 + offset, 1792, b"C"
                at = f"{axis}/{index}"
                try:
                    block = checked(pixels, x, y, BORDER, header + tag + bytes([index]))
                    pairs, mismatch = _control(block, profile, group)
                except DecodeError as exc:
                    issues.append({"at": at, "code": exc.code, "detail": exc.detail})
                    continue
                if mismatch:
                    issues.append(
                        {
                            "at": at,
                            "code": "control_mismatch",
                            "detail": mismatch,
                            "pairs": pairs,
                        }
                    )
                else:
                    controls[axis][str(index)] = pairs

        extra = {}
        if meta["protection"] == "reinforced":
            extra["weighted"] = {}
            for m in range(1, 13):
                try:
                    packet = checked(pixels, 5056, 128 + 128 * m, BORDER, header)
                    pairs = read_weighted(packet, profile, monthrange(year, m)[1], m)
                except DecodeError as exc:
                    issues.append(
                        {"at": f"weighted/{m}", "code": exc.code, "detail": exc.detail}
                    )
                    continue
                extra["weighted"][str(m)] = pairs
                group = groups["month"][m]
                if None not in group:
                    for i, pair in enumerate(pairs):
                        known = [
                            (d, row[i])
                            for d, row in enumerate(group, 1)
                            if row[i] is not None
                        ]
                        if [
                            sum(d * v for d, v in known),
                            sum(d for d, v in known),
                        ] != pair:
                            issues.append(
                                {
                                    "at": f"weighted/{m}",
                                    "code": "weighted_mismatch",
                                    "detail": "weighted control disagrees with intact cells",
                                }
                            )
                            break
    return {
        **extra,
        "status": "damaged" if issues else "ok",
        "header": meta,
        "rows": rows,
        "evidence": evidence,
        "controls": controls,
        "issues": issues,
    }


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python -m zarisql.decode PANEL.png", file=sys.stderr)
        return 2
    try:
        with open(sys.argv[1], "rb") as stream:
            result = read_panel(stream)
    except (DecodeError, OSError) as exc:
        code = exc.code if isinstance(exc, DecodeError) else "file_error"
        print(json.dumps({"code": code, "detail": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return int(result["status"] != "ok")


if __name__ == "__main__":
    sys.exit(main())
