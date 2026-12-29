"""UTC alignment and decimal conversion on small invented hourly responses."""

from datetime import date
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit

import pytest

from tools.surat import (
    ERA5,
    GFS,
    SOURCES,
    Month,
    normalize,
    parse,
    read_month,
    requests,
    tenths,
)


def response(spec):
    # Unsorted hours. Keep both boundary dates and omit the interior dates.
    fields = SOURCES[spec.model][1]
    times = [
        f"{spec.first.replace(day=spec.days)}T09:00",
        f"{spec.first}T08:00",
        f"{spec.first}T09:00",
    ]
    return {
        "meta": {
            "url": spec.url,
            "retrieved": "2026-01-04T12:00:00+00:00",
            "status": 200,
        },
        "response": {
            "model": spec.model,
            "latitude": Decimal("21.25") if spec.model == ERA5 else Decimal("21.14"),
            "longitude": Decimal("72.75"),
            "elevation": 17,
            "utc_offset_seconds": 0,
            "timezone": "GMT",
            "hourly_units": {"time": "iso8601", **dict.fromkeys(fields, "°C")},
            "hourly": {"time": times, **{f: [Decimal("-1.25"), 77, 0] for f in fields}},
        },
    }


def test_pinned_sources_cover_each_requested_month_without_a_seamless_model():
    specs = requests()
    assert len({s.url for s in specs}) == 24
    for s in specs:
        url = urlsplit(s.url)
        params = parse_qs(url.query)
        assert params["latitude"] == ["21.17"] and params["longitude"] == ["72.83"]
        assert params["timezone"] == ["GMT"] and params["temperature_unit"] == [
            "celsius"
        ]
        assert params["start_date"] == [str(s.first)]
        assert params["end_date"] == [str(s.first.replace(day=s.days))]
        if s.model == GFS:
            assert url.hostname == "previous-runs-api.open-meteo.com"
            assert params["models"] == ["gfs_global"]
            assert params["hourly"] == [
                "temperature_2m_previous_day1,temperature_2m_previous_day3,temperature_2m_previous_day7"
            ]
        else:
            assert url.hostname == "archive-api.open-meteo.com"
            assert params["models"] == ["era5"]
            assert params["hourly"] == ["temperature_2m"]


@pytest.mark.parametrize(("year", "n", "last"), [(2024, 366, 29), (2025, 365, 28)])
def test_shuffled_months_and_hours_left_join_only_the_valid_instant(year, n, last):
    items = [response(s) for s in requests(year)]
    items[0]["response"]["hourly"]["temperature_2m_previous_day3"][2] = None
    rows, audit, gaps = normalize(items[::-1], year)
    assert (rows, audit, gaps) == normalize(items, year)
    assert len(rows) == n
    assert rows[0] == (date(year, 1, 1), (0, None, 0, 0))
    assert rows[-1] == (date(year, 12, 31), (-13,) * 4)
    assert dict(rows)[date(year, 2, last)] == (-13,) * 4
    assert rows[1][1] == (None,) * 4
    assert audit[0]["missing_hours"] == 31 * 24 - 3
    assert audit[0]["targets"] == 2
    assert audit[0]["requested_model"] == audit[0]["returned_model"] == GFS
    assert gaps[0] == [f"{year}-01-01", "forecast_72h", "source_null"]
    assert [f"{year}-01-02", "reference", "missing_target_hour"] in gaps
    assert len(gaps) == (n - 24) * 4 + 1


@pytest.mark.parametrize(
    ("token", "expected"),
    [
        ("-100.0", -1000),
        ("100", 1000),
        ("0", 0),
        ("null", None),
        ("-0.05", -1),
        ("0.05", 1),
        ("2.34999999999999999999", 23),
        ("2.35", 24),
        ("-2.35", -24),
    ],
)
def test_signed_tenths_use_exact_decimal_tokens(token, expected):
    assert tenths(parse(token)) == expected


@pytest.mark.parametrize(
    "token", ["true", '"12.5"', "NaN", "Infinity", "-Infinity", "100.001", "-100.001"]
)
def test_invalid_before_rounding(token):
    with pytest.raises(ValueError):
        tenths(parse(token))


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("timezone", "Asia/Kolkata"),
        ("utc_offset_seconds", 19800),
        ("utc_offset_seconds", False),
        ("latitude", 22),
        ("longitude", 74),
        ("elevation", None),
        ("model", "best_match"),
        ("models", ["gfs_seamless"]),
        ("start_date", "2024-12-31"),
        ("end_date", "2025-01-30"),
    ],
)
def test_reject_mismatched_source_and_location(field, bad):
    spec = Month(GFS, date(2025, 1, 1))
    item = response(spec)
    item["response"][field] = bad
    with pytest.raises(ValueError):
        read_month(spec, item)


@pytest.mark.parametrize(
    "bad",
    [
        "2024-12-31T09:00",
        "2025-02-01T09:00",
        "2025-01-02T09:01",
        "2025-01-02T09:00Z",
        "2025-01-02T24:00",
        "2025-01-31T09:00",
    ],
)
def test_reject_wrong_or_duplicate_timestamps(bad):
    spec = requests()[0]
    item = response(spec)
    item["response"]["hourly"]["time"][2] = bad
    with pytest.raises(ValueError, match="timestamp"):
        read_month(spec, item)


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "length",
        "unit",
        "time_unit",
        "off_hour",
        "status",
        "decimal_status",
        "retrieval",
        "url",
    ],
)
def test_reject_bad_hourly_shape_units_or_envelope(fault):
    spec = requests()[1]
    item = response(spec)
    hourly, units = item["response"]["hourly"], item["response"]["hourly_units"]
    if fault == "missing":
        del hourly["temperature_2m"]
    elif fault == "length":
        hourly["temperature_2m"].pop()
    elif fault == "unit":
        units["temperature_2m"] = "°F"
    elif fault == "time_unit":
        units["time"] = "unixtime"
    elif fault == "off_hour":
        hourly["temperature_2m"][1] = -120
    elif fault == "status":
        item["meta"]["status"] = 429
    elif fault == "decimal_status":
        item["meta"]["status"] = Decimal("200.0")
    elif fault == "retrieval":
        item["meta"]["retrieved"] = "2026-01-04"
    else:
        item["meta"]["url"] = requests()[0].url
    with pytest.raises(ValueError):
        read_month(spec, item)


def test_incomplete_duplicate_and_moving_months_fail_closed():
    items = [response(spec) for spec in requests()]
    for malformed in [items[:-1], items + items[:1], items[1:] + items[-1:]]:
        with pytest.raises(ValueError, match="monthly request"):
            normalize(malformed)
    items[2]["response"]["longitude"] = Decimal("72.77")
    with pytest.raises(ValueError, match="grid changed"):
        normalize(items)
    with pytest.raises(ValueError, match="duplicate JSON"):
        parse('{"time": [], "time": [1]}')
