"""Experimental W1 reader. The original basic panel decoder stays independent."""

from io import BytesIO

from .decode import read_panel as read_basic
from .pixels import BORDER, MAX_BYTES, DecodeError, checked, load_panel


def read_panel(source):
    raw = source.read(MAX_BYTES + 1)
    result = read_basic(BytesIO(raw))
    if result["header"]["version"] != 1:
        raise DecodeError("invalid_header", "W1 is a pilot-only experiment")
    result["weighted"] = {}
    with load_panel(BytesIO(raw)) as image:
        pixels = image.load()
        header = checked(pixels, 4160, 1792, BORDER)
        for month in range(1, 13):
            body = checked(pixels, 5056, 256 + 128 * (month - 1), BORDER, header)
            if body[:3] != b"W1" + bytes([month]) or body[-1] & 15:
                raise DecodeError(
                    "invalid_control", "invalid W1 tag, month or alignment"
                )
            word = int.from_bytes(body[3:]) >> 4
            pairs = []
            for shift in (93, 62, 31, 0):
                field = (word >> shift) & 0x7FFFFFFF
                total = field >> 9
                if total >= 1 << 21:
                    total -= 1 << 22
                pairs.append([total, field & 511])
            result["weighted"][str(month)] = pairs
    return result
