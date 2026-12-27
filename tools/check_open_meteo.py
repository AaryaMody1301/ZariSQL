"""Optional live coverage audit. No downloaded values enter the synthetic files."""

import json
import math
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PARAMS = {
    "latitude": "21.1702",
    "longitude": "72.8311",
    "start_date": "2025-01-01",
    "end_date": "2025-12-31",
    "timezone": "GMT",
    "temperature_unit": "celsius",
}
QUERIES = (
    (
        "https://previous-runs-api.open-meteo.com/v1/forecast",
        "gfs_global",
        [f"temperature_2m_previous_day{d}" for d in (1, 3, 7)],
    ),
    ("https://archive-api.open-meteo.com/v1/archive", "era5", ["temperature_2m"]),
)
DATES = tuple((date(2025, 1, 1) + timedelta(days=i)).isoformat() for i in range(365))


def gaps(payload: dict, field: str) -> list[str]:
    """Count only unique UTC targets with a finite numeric temperature."""
    if payload["utc_offset_seconds"] != 0 or payload["hourly_units"][field] != "°C":
        raise ValueError("expected UTC and Celsius")
    hourly = payload["hourly"]
    times = hourly["time"]
    if len(set(times)) != len(times):
        raise ValueError("duplicate hourly timestamps")
    valid = {
        stamp
        for stamp, value in zip(times, hourly[field], strict=True)
        if type(value) in (float, int) and math.isfinite(value)
    }
    return [day for day in DATES if day + "T09:00" not in valid]


def main() -> None:
    print("Surat 2025 at 09:00 UTC, checked", datetime.now(UTC).isoformat())
    for endpoint, model, fields in QUERIES:
        params = {**PARAMS, "models": model, "hourly": ",".join(fields)}
        url = endpoint + "?" + urlencode(params, safe=",")
        print(url)
        request = Request(url, headers={"User-Agent": "ZariSQL/1.0 (coverage check)"})
        with urlopen(request, timeout=45) as response:
            payload = json.load(response)
            print(
                "HTTP",
                response.status,
                "grid",
                payload["latitude"],
                payload["longitude"],
            )
        for field in fields:
            missing = gaps(payload, field)
            print(field, f"{len(DATES) - len(missing)}/{len(DATES)}", "gaps", missing)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError) as exc:
        raise SystemExit(f"Coverage check incomplete: {exc}") from exc
