"""Only local fixtures exercise the optional coverage calculation."""

import pytest

from tools.check_open_meteo import gaps


def response(times, values):
    return {
        "utc_offset_seconds": 0,
        "hourly_units": {"temperature_2m": "°C"},
        "hourly": {"time": times, "temperature_2m": values},
    }


def test_coverage_checks_a_fixed_utc_calendar_including_absent_timestamps():

    payload = response(
        [
            "2025-01-01T09:00",
            "2025-01-02T09:00",
            "2025-01-03T08:00",
            "2025-01-04T09:00",
            "2025-01-05T09:00",
            "2025-12-31T09:00",
        ],
        [0.0, None, 15.3, float("nan"), True, 19.2],
    )
    missing = gaps(payload, "temperature_2m")
    assert len(missing) == 363
    assert missing[:4] == ["2025-01-02", "2025-01-03", "2025-01-04", "2025-01-05"]
    assert missing[-1] == "2025-12-30"


@pytest.mark.parametrize("fault", ["duplicate", "offset", "unit", "truncated"])
def test_coverage_refuses_ambiguous_responses(fault):

    payload = response(["2025-01-01T09:00"], [27.3])
    if fault == "duplicate":
        payload["hourly"]["time"] *= 2
        payload["hourly"]["temperature_2m"] *= 2
    if fault == "offset":
        payload["utc_offset_seconds"] = 19800
    if fault == "unit":
        payload["hourly_units"]["temperature_2m"] = "°F"
    if fault == "truncated":
        payload["hourly"]["temperature_2m"] = []
    with pytest.raises(ValueError):
        gaps(payload, "temperature_2m")
