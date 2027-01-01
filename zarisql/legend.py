"""Layout 2 cartouches. Only the series and year enter the decoration."""

from functools import lru_cache

from PIL import ImageDraw, ImageFont

from .contract import ORIGINS, SERIES, SITES, WEATHER
from .textile import BRONZE, DYES, GOLD, INK, LIGHT, _dot, _leaf, _rosette

MONTHS = [
    "JAN",
    "FEB",
    "MAR",
    "APR",
    "MAY",
    "JUN",
    "JUL",
    "AUG",
    "SEP",
    "OCT",
    "NOV",
    "DEC",
]


@lru_cache
def _font(size):
    # Pillow's bundled font is for people. The reader never samples a glyph.
    return ImageFont.load_default(size=size)


def label(draw, x, y, text, size, color=LIGHT, anchor="mm"):
    draw.text((x, y), text, fill=color, font=_font(size), anchor=anchor)


def _frame(draw, box, dye):
    x, y, w, h = box
    for i, color in ((0, GOLD), (3, INK), (8, BRONZE), (10, INK)):
        draw.rectangle((x + i, y + i, x + w - 1 - i, y + h - 1 - i), color)
    for u in (x + 19, x + w - 20):
        for v in (y + 19, y + h - 20):
            _rosette(draw, u, v, 15, 8, dye.glint)
            _dot(draw, u, v, 3, LIGHT)


def _axes(draw, dye):
    # The first rosette also carries the eight orientation stitches.
    draw.rectangle((0, 64, 127, 191), INK, GOLD, 3)
    _rosette(draw, 64, 128, 59, 8, dye.body)
    draw.polygon([(64, 100), (48, 144), (64, 135), (80, 144)], LIGHT, GOLD)
    for d in range(1, 32):
        x = 64 + 128 * d
        _dot(draw, x, 128, 27, GOLD)
        _dot(draw, x, 128, 24, INK)
        label(draw, x, 128, f"{d:02}", 28)
    for m, month in enumerate(MONTHS):
        y = 256 + m * 128
        for radius, color in ((61, GOLD), (57, INK)):
            draw.polygon(
                [
                    (64, y - radius),
                    (64 + radius, y),
                    (64, y + radius),
                    (64 - radius, y),
                ],
                color,
            )
        for sign in (-1, 1):
            _dot(draw, 64, y + sign * 29, 4, dye.glint)
        label(draw, 64, y, month, 25)


def decorate(image, series, year, palette, reinforced=False):
    spec = SERIES[series]
    weather = spec.profile == WEATHER
    dye = DYES[palette]
    draw = ImageDraw.Draw(image)
    _axes(draw, dye)
    x = 4608
    for y in (64, 1728):
        _frame(draw, (4224, y, 768, 128), dye)
    location = SITES[spec.site].replace("_", " ")
    label(draw, x, 111, f"{location}    /    {year:04}", 52)
    detail = (
        "21.17 N    72.83 E    /    09:00 UTC"
        if weather
        else "SAME-DAY INSPECTIONS    /    LOCAL DATE"
    )
    label(
        draw, x, 162, ORIGINS[spec.origin].upper() + "    /    " + detail, 22, dye.glint
    )

    _frame(draw, (4352, 704, 512, 512), dye)
    label(
        draw,
        x,
        750,
        "Z A R I S Q L    /    02    /    " + ("REINFORCED" if reinforced else "BASIC"),
        24,
    )
    for y in (784, 1032):
        draw.line((4396, y, 4820, y), BRONZE, 2)
        draw.polygon([(x - 10, y), (x, y - 6), (x + 10, y), (x, y + 6)], GOLD)
    names = (
        ("24 h", "72 h", "168 h", "ERA5")
        if weather
        else ("Produced", "Inspected", "Rejected", "Downtime")
    )
    y = 908
    for name, dx, dy in zip(names, (0, 1, 0, -1), (-1, 0, 1, 0), strict=True):
        _leaf(draw, (x, y), (x + dx * 68, y + dy * 68), 26, dye.body)
        _leaf(draw, (x, y), (x + dx * 52, y + dy * 52), 10, GOLD)
        label(draw, x + dx * 156, y + dy * 94, name, 27)
    _dot(draw, x, y, 13, dye.jewel)
    _dot(draw, x, y, 6, LIGHT)
    unit = (
        "2 m air temperature   /   tenths of °C"
        if weather
        else "Counts in units   /   downtime in minutes"
    )
    label(draw, x, 1068, unit, 22, dye.glint)
    label(draw, x, 1105, "Gold borders   /   sum + valid count", 22)
    label(draw, x, 1140, "Right by month   /   bottom by day", 22)
    label(draw, x, 1175, "Diamond   /   no calendar date", 22)
    if spec.source == 1:
        credit = (
            "Weather data by Open-Meteo.com   /   CC BY 4.0",
            "NOAA NCEP GFS   /   Copernicus C3S & ECMWF ERA5 reanalysis",
            "Selected UTC hour, rounded and woven   /   creativecommons.org/licenses/by/4.0",
        )
    else:
        credit = (
            ORIGINS[spec.origin].upper()
            + (" WEATHER" if weather else " MANUFACTURING"),
            "Forecasts and reference"
            if weather
            else "Rejections are a subset of inspections",
            "Daily summaries only   /   4095 means a source null",
        )
    for j, line in enumerate(credit):
        label(
            draw, x, 1758 + j * 35, line, (26, 22, 18)[j], (LIGHT, LIGHT, dye.glint)[j]
        )
