"""Publish clean layout 2 originals and check every field and control offline."""

import argparse
import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

from zarisql.contract import COLUMNS, SERIES, series_metadata
from zarisql.decode import read_panel
from zarisql.legend import label
from zarisql.stitches import header
from zarisql.textile import BRONZE, DYES, GOLD, INK, LIGHT
from zarisql.weave import STITCHES, render

from .day03 import compare, expected
from .phase01 import DATA, publish
from .tabular import csv_bytes, parse_csv

INPUTS = DATA / "phase01"
EXAMPLES = {
    "surat": ("surat_gfs_era5_2025", "lagoon"),
    "plant-a": ("synthetic_factory_a_2025", "lac"),
    "plant-b": ("synthetic_factory_b_2025", "lac"),
}


def png(image, level=6):
    stream = BytesIO()
    image.save(stream, format="PNG", compress_level=level)
    return stream.getvalue()


def locator(panel, values):
    """Magnify January 1 of the Surat original in a separate reading guide."""
    guide = Image.new("RGB", (1664, 1056), INK)
    draw = ImageDraw.Draw(guide)
    mint = DYES["lagoon"].glint

    def line(x, y, text, size=26, color=LIGHT):
        label(draw, x, y, text, size, color, "lm")

    line(
        64,
        49,
        "Z A R I S Q L     /     02      +      SURAT     /     01 JAN 2025     /     09:00 UTC",
        22,
        mint,
    )
    line(64, 106, "Reading a day", 52)
    line(898, 106, "Four petals, clockwise from north", 38)
    draw.rectangle((59, 169, 836, 946), outline=GOLD, width=2)
    tile = panel.crop((128, 192, 256, 320))
    guide.paste(tile.resize((768, 768), Image.Resampling.NEAREST), (64, 174))
    for direction, x, y in [
        ("N", 448, 183),
        ("E", 823, 558),
        ("S", 448, 933),
        ("W", 73, 558),
    ]:
        draw.ellipse((x - 22, y - 22, x + 22, y + 22), INK, GOLD, 2)
        label(draw, x, y, direction, 25)
    for x, name in zip(
        (898, 976, 1150, 1316), ("AT", "FIELD", "VALUE", "12 STITCHES"), strict=True
    ):
        line(x, 193, name, 21, mint)
    for i, (direction, name, q) in enumerate(
        zip("NESW", ("24 h", "72 h", "168 h", "ERA5"), values, strict=True)
    ):
        y = 265 + i * 75
        draw.line((898, y - 38, 1598, y - 38), BRONZE, 1)
        for x, text in zip(
            (898, 976, 1150), (direction, name, f"{q / 10:.1f} °C"), strict=True
        ):
            line(x, y, text, 30)
        bits = f"{q + 1000:012b}"
        line(1316, y, "  ".join(bits[j : j + 4] for j in range(0, 12, 4)), 29)
    draw.line((898, 528, 1598, 528), GOLD, 2)
    for i, stitch in enumerate(STITCHES):
        x = 898 + 350 * i
        guide.paste(stitch.resize((70, 70), Image.Resampling.NEAREST), (x, 563))
        line(x + 90, 598, ("0    Down to right", "1    Up to right")[i], 27)
    for i, text in enumerate(
        (
            "Start at the tip of the north petal. Read each",
            "row left to right, then move toward the centre.",
            "Turn the reading order with each petal.",
            "Subtract 1000 for tenths of °C. 4095 means null.",
            "The centre marks a date. Four diagonal buds",
            "carry the 16 bits of this flower’s local check.",
        )
    ):
        line(898, 678 + 43 * i + 16 * (i // 3), text, 27, mint if i == 3 else LIGHT)
    draw.line((64, 984, 1598, 984), BRONZE, 2)
    line(
        64,
        1019,
        "6x detail   /   Weather data by Open-Meteo.com   /   NOAA NCEP and Copernicus C3S & ECMWF   /   Selected hour, rounded and drawn   /   CC BY 4.0",
        21,
    )
    return png(guide)


def verify(series, rows, raw):
    """Compare a direct read and a fresh encoding of only the RGB array."""
    profile = SERIES[series].profile
    truth = expected(profile, 2025, rows)
    truth["header"].update(version=2, **series_metadata(series))
    with (
        Image.open(BytesIO(raw)) as panel,
        Image.frombytes("RGB", panel.size, panel.tobytes()) as pixels,
    ):
        stripped = png(pixels, level=1)
    checks = {
        key: compare(truth, read_panel(BytesIO(data)))
        for key, data in (("original", raw), ("from_rgb", stripped))
    }
    if any(checks.values()):
        raise ValueError(f"{series} failed comparison: {checks}")
    fields = [v for _, row in rows for v in row]
    return {
        "png_bytes": len(raw),
        "header_hex": header(profile, 2025, series=series).hex(),
        "dates": len(rows),
        "fields": len(fields),
        "source_nulls": fields.count(None),
        "control_pairs": sum(
            len(pairs) for axis in truth["controls"].values() for pairs in axis.values()
        ),
        "mismatches": checks,
    }


def build():
    manifest = json.loads((INPUTS / "manifest.json").read_bytes())
    files, results = {}, {}
    for series, (table, palette) in EXAMPLES.items():
        profile = SERIES[series].profile
        key = f"tables/{table}.csv"
        raw = (INPUTS / key).read_bytes()
        columns = ["date", *COLUMNS[profile]]
        rows = parse_csv(columns, raw)
        if (
            sha256(raw).hexdigest() != manifest["sha256"][key]
            or csv_bytes(columns, rows) != raw
        ):
            raise ValueError(f"expected the canonical Phase 01 table {key}")
        name = f"{series}-2025.png"
        with render(profile, 2025, rows, palette, series=series) as panel:
            files[name] = png(panel)
            if series == "surat":
                files["locator.png"] = locator(panel, rows[0][1])
        results[name] = verify(series, rows, files[name])
    report = {
        "layout": 2,
        "protection": "basic",
        "bits_per_2025_panel": {
            "core": 365 * 4 * 12,
            "calendar_markers": 372,
            "compass": 8,
            "header": 19 * 8,
            "header_check": 16,
            "day_checks": 365 * 16,
            "border_pairs": 43 * 4 * (32 + 5),
            "border_padding": 43 * 4,
            "border_checks": 43 * 16,
        },
        "panels": results,
    }
    files["verification.json"] = (json.dumps(report, indent=2) + "\n").encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        files = build()
        publish(files, args.out)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(files["verification.json"].decode(), end="")


if __name__ == "__main__":
    main()
