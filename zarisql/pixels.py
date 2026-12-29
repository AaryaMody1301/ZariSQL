"""Bounded PNG input and exact stitch sampling from the published pixel map."""

import zlib
from binascii import crc32, crc_hqx
from io import BytesIO
from typing import BinaryIO

from PIL import Image

MAX_BYTES = 32 << 20
SIZE = (5120, 1920)


class DecodeError(ValueError):
    def __init__(self, code: str, detail: str):
        self.code = code
        self.detail = detail
        super().__init__(f"{code}: {detail}")


def _check_container(raw: bytes) -> None:
    """Only admit one RGB raster. Check all chunk boundaries before Pillow."""
    if len(raw) > MAX_BYTES or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise DecodeError("unsupported_file", "expected a PNG of at most 32 MiB")
    data = memoryview(raw)
    start = 8
    inflater = zlib.decompressobj()
    remaining = 0
    while start + 12 <= len(data):
        length = int.from_bytes(data[start : start + 4])
        kind = raw[start + 4 : start + 8]
        end = start + 8 + length
        if end + 4 > len(data) or crc32(data[start + 4 : end]) != int.from_bytes(
            data[end : end + 4]
        ):
            raise DecodeError("unsupported_file", "truncated or corrupt PNG chunk")
        if start == 8:
            body = data[start + 8 : end]
            if (
                kind != b"IHDR"
                or length != 13
                or (int.from_bytes(body[:4]), int.from_bytes(body[4:8])) != SIZE
                or body[8:12] != b"\x08\x02\x00\x00"
                or body[12] > 1
            ):
                raise DecodeError("unsupported_file", "expected 5120 x 1920, RGB 8-bit")
            # One filter byte per scanline. At this fixed size, Adam7's
            # seven passes have 1/8 + 1/8 + 1/8 + 1/4 + 1/4 + 1/2 + 1/2 rows.
            width, height = SIZE
            filters = height if body[12] == 0 else height * 15 // 8
            remaining = width * height * 3 + filters
        elif kind == b"IDAT":
            # Pillow can stop once the raster is filled, even if the zlib
            # trailer is absent. Require exactly one bounded, complete stream.
            try:
                remaining -= len(
                    inflater.decompress(data[start + 8 : end], remaining + 1)
                )
            except zlib.error as exc:
                raise DecodeError(
                    "unsupported_file", "invalid PNG compression"
                ) from exc
            if remaining < 0 or inflater.unused_data:
                raise DecodeError("unsupported_file", "extra PNG image data")
        elif kind == b"IEND" and not length and end + 4 == len(data):
            if not inflater.eof or remaining:
                raise DecodeError("unsupported_file", "incomplete PNG image data")
            return
        else:
            raise DecodeError(
                "unsupported_file", "unexpected PNG chunk or trailing data"
            )
        start = end + 4
    raise DecodeError("unsupported_file", "incomplete PNG")


def load_panel(source: BinaryIO) -> Image.Image:
    raw = source.read(MAX_BYTES + 1)
    _check_container(raw)
    try:
        image = Image.open(BytesIO(raw), formats=("PNG",))
        image.load()
        return image
    except (OSError, SyntaxError, ValueError) as exc:
        raise DecodeError("unsupported_file", "cannot read PNG raster") from exc


def _quarters(offsets):
    for _ in range(4):
        yield from offsets
        offsets = [(-dy, dx) for dx, dy in offsets]


FLOWER = (
    *_quarters(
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
        ]
    ),
    *_quarters([(23, -31), (31, -31), (23, -23), (31, -23)]),
)
BORDER = tuple(
    (3 + 7 * (j - n // 2), 7 * r - 46)
    for r, n in enumerate((6, 8, 10, 12, 14, 16, 18, 18, 16, 14, 12, 10, 8, 6))
    for j in range(n)
)

# (u, v, tone index) for every pixel, including the background ring.
_MASKS = tuple(
    tuple(
        (u, v, int(abs(u + sign * v) <= 1 and max(abs(u), abs(v)) <= 2))
        for v in range(-3, 4)
        for u in range(-3, 4)
    )
    for sign in (-1, 1)
)


def bit(pixels, x: int, y: int) -> int:
    tones = pixels[x - 3, y - 3], pixels[x, y]
    slope = int(pixels[x + 2, y - 2] == tones[1])
    # Direction alone carries the bit. Reject nearly invisible two-tone masks.
    (r, g, b), (u, v, w) = tones
    contrast = abs(77 * (r - u) + 150 * (g - v) + 29 * (b - w))
    if contrast < 96 * 256 or any(
        pixels[x + u, y + v] != tones[t] for u, v, t in _MASKS[slope]
    ):
        raise DecodeError("invalid_symbol", f"broken stitch at ({x}, {y})")
    return slope


def checked(pixels, x: int, y: int, offsets, context: bytes = b"") -> bytes:
    """Verify the independent CRC for exactly this block before use."""
    word = 0
    for dx, dy in offsets:
        word = word * 2 + bit(pixels, x + dx, y + dy)
    body = (word >> 16).to_bytes(len(offsets) // 8 - 2)
    if crc_hqx(context + body, 0xFFFF) != (word & 0xFFFF):
        raise DecodeError("bad_check", f"failed local check at ({x}, {y})")
    return body
