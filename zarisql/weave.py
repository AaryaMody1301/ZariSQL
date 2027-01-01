"""Weave pilot examples or render an explicit layout 2 series."""

import argparse
import csv
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from PIL import Image

from .contract import FACTORY, WEATHER, Record, Slot, build_grid, controls
from .datasets import read_records
from .legend import decorate
from .stitches import border_bytes, day_bytes, header, weighted_bytes
from .textile import SILK, cloth

PITCH = 128
ORIGIN = (192, 256)  # centre of January 1
CORNER = (4160, 1792)  # header, aligned with row and column controls


def _turns(points):
    """Repeat clockwise, preserving order within each quarter."""
    for _ in range(4):
        yield from points
        points = [(-y, x) for x, y in points]


COMPASS = [
    (0, -40),
    (28, -28),
    (40, 0),
    (28, 28),
    (0, 40),
    (-28, 28),
    (-40, 0),
    (-28, -28),
]
PETAL = [
    (x, -49 + 7 * row)
    for row, n in enumerate((1, 2, 3, 3, 2, 1))
    for x in range(-4 * (n - 1), 4 * n, 8)
]
CHECK = [(x, y) for y in (-31, -23) for x in (23, 31)]
MOTIF = [*_turns(PETAL), *_turns(CHECK)]
MEDALLION = [
    (7 * (col - n // 2) + 3, 7 * row - 46)
    for row in range(14)
    for n in [6 + 2 * min(row, 13 - row)]
    for col in range(n)
]


def _stitch(bit: int) -> Image.Image:
    tile = Image.new("RGB", (7, 7), SILK)
    for y in range(-2, 3):
        for x in range(-2, 3):
            if abs(x + y if bit else x - y) <= 1:
                tile.putpixel((x + 3, y + 3), (255, 214, 129))
    return tile


STITCHES = (_stitch(0), _stitch(1))


def _sew(image, x, y, anchors, packet):
    bits = (byte >> n & 1 for byte in packet for n in range(7, -1, -1))
    for (dx, dy), bit in zip(anchors, bits, strict=True):
        image.paste(STITCHES[bit], (x + dx - 3, y + dy - 3))


def render(
    profile: str,
    year: int,
    records: Iterable[Record],
    palette: str,
    *,
    series: str | None = None,
    reinforced: bool = False,
) -> Image.Image:
    """Omit series only for the synthetic layout 1 pilot."""
    meta = header(profile, year, series=series, reinforced=reinforced)
    grid = build_grid(profile, year, records)
    padding = {
        (m, d)
        for m, row in enumerate(grid)
        for d, cell in enumerate(row)
        if cell is Slot.NON_DATE
    }
    image = cloth(palette, padding)
    if series is not None:
        decorate(image, series, year, palette, reinforced)
        _sew(image, 64, 128, COMPASS, b"\xd3" if reinforced else b"\xd2")
    for m, row in enumerate(grid):
        y = ORIGIN[1] + PITCH * m
        if reinforced:
            _sew(image, 5056, y, MEDALLION, weighted_bytes(meta, m + 1, row))
        for d, cell in enumerate(row):
            x = ORIGIN[0] + PITCH * d
            image.paste(STITCHES[int(cell is Slot.NON_DATE)], (x - 3, y - 3))
            if cell is not Slot.NON_DATE:
                packet = day_bytes(
                    profile,
                    date(year, m + 1, d + 1),
                    cell,
                    series=series,
                    reinforced=reinforced,
                )
                _sew(image, x, y, MOTIF, packet)

    for (axis, index), pairs in controls(grid).items():
        if axis == "year":
            continue
        x, y = CORNER
        if axis == "month":
            y = ORIGIN[1] + (index - 1) * PITCH
        else:
            x = ORIGIN[0] + (index - 1) * PITCH
        _sew(image, x, y, MEDALLION, border_bytes(meta, axis, index, pairs))
    _sew(image, *CORNER, MEDALLION, meta)
    return image


def _save(image: Image.Image, path: Path) -> None:
    image.save(path, format="PNG")
    print(f"{path.name}  {image.width}x{image.height}  {path.stat().st_size} bytes")


def weave_examples(data: Path, out: Path) -> None:
    """Generate the three originals, two palette previews and one magnified day."""
    out.mkdir(parents=True, exist_ok=True)
    for profile, year, palette, name in [
        (WEATHER, 2025, "lagoon", "surat-2025"),
        (FACTORY, 2025, "lac", "factory-2025"),
        (WEATHER, 2024, "lac", "surat-2024"),
    ]:
        records = read_records(data / f"synthetic_{profile}_{year}.csv", profile)
        panel = render(profile, year, records, palette)
        _save(panel, out / f"{name}.png")
        if year == 2025:
            preview = panel.resize((1600, 600), Image.Resampling.LANCZOS)
            _save(preview, out / f"preview-{palette}.png")
            if profile == WEATHER:
                tile = panel.crop((128, 192, 256, 320))
                zoom = tile.resize((1024, 1024), Image.Resampling.NEAREST)
                _save(zoom, out / "motif.png")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--out", type=Path, default=Path("artwork"))
    args = parser.parse_args()
    try:
        weave_examples(args.data, args.out)
    except (ValueError, csv.Error, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
