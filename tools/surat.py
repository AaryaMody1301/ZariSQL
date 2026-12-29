"""Offline adapter for fixed-lead Surat GFS and ERA5 monthly responses."""

import gzip
import json
import zlib
from calendar import monthrange
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlencode

from zarisql.contract import WEATHER, build_grid

YEAR = 2025
MAX_SNAPSHOT_BYTES = 4_000_000
POINT = {"latitude": "21.17", "longitude": "72.83"}
COLUMNS = ("forecast_24h", "forecast_72h", "forecast_168h", "reference")
GFS, ERA5 = "gfs_global", "era5"
SOURCES = {
    GFS: (
        "https://previous-runs-api.open-meteo.com/v1/forecast",
        tuple(f"temperature_2m_previous_day{d}" for d in (1, 3, 7)),
    ),
    ERA5: ("https://archive-api.open-meteo.com/v1/archive", ("temperature_2m",)),
}


@dataclass(frozen=True)
class Month:
    model: str
    first: date

    @property
    def days(self):
        return monthrange(self.first.year, self.first.month)[1]

    @property
    def url(self):
        endpoint, fields = SOURCES[self.model]
        query = {
            **POINT,
            "start_date": self.first.isoformat(),
            "end_date": self.first.replace(day=self.days).isoformat(),
            "timezone": "GMT",
            "temperature_unit": "celsius",
            "models": self.model,
            "hourly": ",".join(fields),
        }
        return endpoint + "?" + urlencode(query, safe=",")


def requests(year=YEAR):
    return [Month(model, date(year, m, 1)) for m in range(1, 13) for model in SOURCES]


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def _bad_number(value):
    raise ValueError(f"non-finite JSON number {value}")


def parse(data):
    return json.loads(
        data, parse_float=Decimal, object_pairs_hook=_unique, parse_constant=_bad_number
    )


def _number(value):
    if type(value) not in (int, Decimal) or not Decimal(value).is_finite():
        raise ValueError("expected a finite decimal number")
    return Decimal(value)


def _temperature(value):
    n = _number(value)
    if not -100 <= n <= 100:
        raise ValueError("temperature outside -100 to 100 Celsius")
    return n


def tenths(value):
    if value is None:
        return None
    n = _temperature(value)
    return int(n.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP) * 10)


def _grid(payload):
    grid = {k: _number(payload[k]) for k in (*POINT, "elevation")}
    for key, requested in POINT.items():
        bound = Decimal("0.25")
        if not Decimal(requested) - bound <= grid[key] <= Decimal(requested) + bound:
            raise ValueError(f"{key} outside the Surat grid tolerance")
    if not -500 <= grid["elevation"] <= 9000:
        raise ValueError("invalid elevation")
    return {key: float(value) for key, value in grid.items()}


def read_month(spec, item, *, grids=None):
    """Match an exact request to its envelope, then align by UTC instant."""
    try:
        meta, payload = item["meta"], item["response"]
        if (
            meta["url"] != spec.url
            or type(meta["status"]) is not int
            or meta["status"] != 200
        ):
            raise ValueError("request or HTTP status mismatch")
        if datetime.fromisoformat(meta["retrieved"]).tzinfo != UTC:
            raise ValueError("expected UTC retrieval time")
        for field, expected in (
            ("model", spec.model),
            ("start_date", spec.first.isoformat()),
            ("end_date", spec.first.replace(day=spec.days).isoformat()),
        ):
            if field in payload and payload[field] != expected:
                raise ValueError(f"unexpected {field}")
        if "models" in payload and payload["models"] not in (spec.model, [spec.model]):
            raise ValueError("unexpected models")
        offset = payload["utc_offset_seconds"]
        if (
            type(offset) is not int
            or offset != 0
            or payload["timezone"] not in ("GMT", "UTC")
        ):
            raise ValueError("expected UTC")
        grid = _grid(payload)
        hourly, units = payload["hourly"], payload["hourly_units"]
        fields = SOURCES[spec.model][1]
        if units["time"] != "iso8601" or any(units[f] != "°C" for f in fields):
            raise ValueError("expected ISO 8601 hours and Celsius")
        times = hourly["time"]
        if not isinstance(times, list) or not 0 < len(times) <= spec.days * 24:
            raise ValueError("invalid hourly time array")
        if any(
            not isinstance(hourly[f], list) or len(hourly[f]) != len(times)
            for f in fields
        ):
            raise ValueError("unaligned hourly values")
        expected_hours = {
            f"{spec.first.replace(day=d)}T{h:02}:00"
            for d in range(1, spec.days + 1)
            for h in range(24)
        }
        if not set(times) <= expected_hours:
            raise ValueError("unexpected UTC timestamp")
        if len(set(times)) != len(times):
            raise ValueError("duplicate timestamp")
        targets = {}
        for i, stamp in enumerate(times):
            row = tuple(hourly[f][i] for f in fields)
            for value in row:
                if value is not None:
                    _temperature(value)
            if stamp.endswith("T09:00"):
                targets[date.fromisoformat(stamp[:10])] = row
        if grids is not None and grids.setdefault(spec.model, grid) != grid:
            raise ValueError(f"grid changed within {spec.model}")
        audit = {
            "requested_model": spec.model,
            "returned_model": payload.get("model", payload.get("models")),
            "url": spec.url,
            "retrieved": meta["retrieved"],
            "status": meta["status"],
            "hours": len(times),
            "missing_hours": len(expected_hours) - len(times),
            "targets": len(targets),
            "grid": grid,
        }
        return targets, audit
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(
            f"malformed monthly response for {spec.model} {spec.first}"
        ) from exc


def normalize(items, year=YEAR):
    """Require every request, but keep missing hours and source nulls distinct."""
    if not isinstance(items, list) or not items:
        raise ValueError("expected monthly responses")
    expected = requests(year)
    try:
        by_url = {item["meta"]["url"]: item for item in items}
    except (KeyError, TypeError) as exc:
        raise ValueError("missing monthly request URL") from exc
    if len(by_url) != len(items) or set(by_url) != {s.url for s in expected}:
        raise ValueError("duplicate, missing or unexpected monthly request")

    start = date(year, 1, 1)
    calendar = {
        start + timedelta(days=i): [None] * 4
        for i in range((date(year + 1, 1, 1) - start).days)
    }
    grids, audit, gaps = {}, [], []
    for spec in expected:
        targets, entry = read_month(spec, by_url[spec.url], grids=grids)
        audit.append(entry)
        columns = range(3) if spec.model == GFS else (3,)
        for i in range(spec.days):
            day = spec.first + timedelta(days=i)
            row = targets.get(day, (None,) * len(columns))
            for col, value in zip(columns, row, strict=True):
                calendar[day][col] = tenths(value)
                if value is None:
                    reason = "source_null" if day in targets else "missing_target_hour"
                    gaps.append([day.isoformat(), COLUMNS[col], reason])
    records = [(d, tuple(values)) for d, values in calendar.items()]
    build_grid(WEATHER, year, records)
    return records, audit, sorted(gaps)


def read_limited(source):
    """Bound both the compressed snapshot and the expanded response data."""
    raw = source.read(MAX_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("snapshot exceeds size limit")
    return raw


def load_snapshot(path):
    """Normalize a gzip path or an in-memory copy of the compressed bytes."""
    try:
        with gzip.open(path, "rb") as source:
            raw = read_limited(source)
    except (gzip.BadGzipFile, EOFError, zlib.error) as exc:
        raise ValueError("invalid or truncated weather snapshot") from exc
    return normalize(parse(raw))
