"""Calendar and field rules. All calculations use the original integer units."""

from calendar import monthrange
from collections.abc import Iterable
from datetime import date
from enum import Enum
from itertools import chain, pairwise
from typing import NamedTuple

BITS_PER_FIELD = 12
NULL_CODE = (1 << BITS_PER_FIELD) - 1
WEATHER = "surat_weather"
FACTORY = "manufacturing"
FIELDS = {
    WEATHER: (
        "forecast_24h_tenths_c",
        "forecast_72h_tenths_c",
        "forecast_168h_tenths_c",
        "era5_tenths_c",
    ),
    FACTORY: (
        "units_produced",
        "units_inspected",
        "units_rejected",
        "downtime_minutes",
    ),
}

# Layout 2 has a closed vocabulary. These IDs identify a schema and source,
# never a row, seed, or lookup key for the recovery engine.
COLUMNS = {
    WEATHER: ("forecast_24h", "forecast_72h", "forecast_168h", "reference"),
    FACTORY: FIELDS[FACTORY],
}
ORIGINS = {1: "synthetic", 2: "real", 3: "custom"}
SITES = {1: "SURAT", 2: "PLANT_A", 3: "PLANT_B", 4: "FACTORY"}
SOURCES = {
    1: ("OPEN_METEO", "gfs_global", "era5"),
    2: ("SYNTHETIC",),
    3: ("CUSTOM",),
}


class Series(NamedTuple):
    profile: str
    origin: int
    site: int
    source: int

    @property
    def target(self) -> tuple[int, int, int]:
        """Requested hundredths of degrees and minutes UTC, or a local business day."""
        return (2117, 7283, 540) if self.profile == WEATHER else (-32768, -32768, 65535)


SERIES = {
    "surat": Series(WEATHER, 2, 1, 1),
    "plant-a": Series(FACTORY, 1, 2, 2),
    "plant-b": Series(FACTORY, 1, 3, 2),
    "synthetic-weather": Series(WEATHER, 1, 1, 2),
    "synthetic-factory": Series(FACTORY, 1, 4, 2),
    "custom-weather": Series(WEATHER, 3, 1, 3),
    "custom-factory": Series(FACTORY, 3, 4, 3),
}


def series_metadata(name: str) -> dict:
    series = SERIES[name]
    weather = series.profile == WEATHER
    lat, lon, minute = series.target
    return {
        "series": name,
        "origin": ORIGINS[series.origin],
        "location": SITES[series.site],
        "latitude_e2": lat if weather else None,
        "longitude_e2": lon if weather else None,
        "valid_minute_utc": minute if weather else None,
        "sources": list(SOURCES[series.source]),
        "columns": ["date", *COLUMNS[series.profile]],
    }


class Slot(Enum):
    """Neither state is a source value. A source null is None inside a day."""

    NON_DATE = "non-date"
    ERASED = "erased"


type Values = tuple[int | None, ...]
type Record = tuple[date, Values]
type Grid = tuple[tuple[Values | Slot, ...], ...]


def field_bounds(profile: str, field: str) -> tuple[int, int]:
    """Inclusive source bounds shared by record and aggregate validation."""
    if field not in FIELDS[profile]:
        raise ValueError(f"unknown field {field!r} for {profile}")
    if profile == WEATHER:
        return -1000, 1000
    return 0, 1440 if field == "downtime_minutes" else NULL_CODE - 1


def validate_values(profile: str, day: date, values: Values) -> None:
    """Check the source units and count relationships before using a day's values."""
    fields = FIELDS[profile]
    if values is Slot.ERASED:
        raise ValueError(f"{day}: erased day cannot enter source data")
    if not isinstance(values, tuple) or len(values) != len(fields):
        raise ValueError(f"{day}: expected four fields")
    for field, value in zip(fields, values, strict=True):
        if value is None:
            continue
        low, high = field_bounds(profile, field)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(
                f"{day}: {field} must be an integer in [{low}, {high}] or null"
            )

    if profile == FACTORY:
        known = [n for n in values[:3] if n is not None]
        if any(a < b for a, b in pairwise(known)):
            raise ValueError(f"{day}: expected produced >= inspected >= rejected")


def build_grid(profile: str, year: int, records: Iterable[Record]) -> Grid:
    """Require one record per real date and pad only structurally absent dates."""
    if profile not in FIELDS:
        raise ValueError(f"unknown profile {profile!r}")
    by_date = {}
    for day, values in records:
        if type(day) is not date or day.year != year:
            raise ValueError(f"{day}: invalid date or wrong year for {year}")
        if day in by_date:
            raise ValueError(f"{day}: duplicate date")
        validate_values(profile, day, values)
        by_date[day] = values

    rows = []
    for month in range(1, 13):
        length = monthrange(year, month)[1]
        row = []
        for number in range(1, length + 1):
            day = date(year, month, number)
            if day not in by_date:
                raise ValueError(f"{day}: missing date")
            row.append(by_date[day])
        rows.append(tuple(row + [Slot.NON_DATE] * (31 - length)))
    return tuple(rows)


class Total(NamedTuple):
    total: int
    count: int


def _totals(cells: Iterable[Values | Slot]) -> tuple[Total, ...]:
    sums = [0] * 4
    counts = [0] * 4
    for cell in cells:
        if cell is Slot.NON_DATE:
            continue
        if cell is Slot.ERASED:
            raise ValueError("cannot recompute source totals from erased evidence")
        for i, value in enumerate(cell):
            if value is not None:
                sums[i] += value
                counts[i] += 1
    return tuple(map(Total, sums, counts))


def controls(grid: Grid) -> dict[tuple[str, int], tuple[Total, ...]]:
    """Return per-field controls for each axis of a validated grid."""
    result = {}
    for month, row in enumerate(grid, 1):
        result["month", month] = _totals(row)
    for number, column in enumerate(zip(*grid, strict=True), 1):
        result["day", number] = _totals(column)
    result["year", 0] = _totals(chain.from_iterable(grid))
    return result
