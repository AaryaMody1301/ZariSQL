# ZariSQL feasibility status

**Day 1 passed.** The two profiles share a tested [calendar contract](FORMAT.md).
No Day 1 blockers remain. The next prompt is `Day_02_Weave_PNG.txt`.

| Day | Question | Status |
| --- | --- | --- |
| 1 · Data | Can both profiles represent complete years with unambiguous units and missingness? | Passed |
| 2 · Artwork | Can a visible textile carry the fields and controls? | Pending |
| 3 · Independent decoding | Can a separate reader extract previously unseen values? | Pending |
| 4 · Recovery | Which missing values are determined and which remain ambiguous? | Pending |
| 5 · SQL and decision | Which query results are provable? Should work proceed, change or stop? | Pending |

## Measured synthetic files

Each size includes the header and final LF. Each profile-year contains four
intentional source nulls, one per measurement field. Every real date is
present exactly once. The 2024 calendars include February 29.

| File | Daily records | Present values per field | Bytes |
| --- | ---: | ---: | ---: |
| [Surat weather 2024](../data/synthetic_surat_weather_2024.csv) | 366 | 365 | 9,956 |
| [Surat weather 2025](../data/synthetic_surat_weather_2025.csv) | 365 | 364 | 9,929 |
| [Manufacturing 2024](../data/synthetic_manufacturing_2024.csv) | 366 | 365 | 9,478 |
| [Manufacturing 2025](../data/synthetic_manufacturing_2025.csv) | 365 | 364 | 9,450 |

Together the four calendars contain 1,462 records and occupy 38,813 bytes.
The separate [controls file](../data/synthetic_controls.csv) adds 36,888 bytes.
It contains 704 pairs across four calendars, four fields and 44 groups
per field. The examples and controls total 75,701 bytes.

For a spot check, the synthetic January 2025 24-hour forecast sums to 8,400
tenths of °C across 30 known values. January 9 has a blank forecast.
The synthetic reference on that date is still present, so its count is
independent of the forecast count.

## Verification

The prepared Cloud environment used Python 3.12.14, pytest 9.2.0 and
Ruff 0.17.8. From the repository root, the Day 1 commands were

```sh
python -m zarisql generate
python -m zarisql validate
wc -lc data/*.csv
python -m pytest -q
ruff check .
ruff format --check .
```

- **50 tests passed.** The suite exercises invalid and duplicate dates, missing dates, leap days, field ranges, cross-field rules, nulls, zero, padding, erasures, damaged files and deterministic generation.
- A separate grouping of the raw CSV records matched all 704 stored sums and counts. Fresh generation matched every checked-in CSV byte for byte.
- A Linux `strace` run with `-f -qq -e trace=network -e signal=none` recorded zero network system calls for pytest and its child processes. Tests of coverage logic use local fixtures.
- Both Ruff checks passed. The commands for the synthetic data do not require a network connection. No paid services or private factory data were used.

## Separate Open-Meteo availability check

The optional command `python tools/check_open_meteo.py` checked Surat at
21.1702° N, 72.8311° E for January 1 through December 31, 2025. The Cloud
clock recorded the check at 2026-12-27 08:33 UTC. It used the
[Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api)
with `gfs_global` and the [Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api)
with `era5`. Both requests returned HTTP 200 with 8,760 unique hourly
timestamps each. Each target had to have a finite numeric 2 m temperature
in °C at exactly 09:00 UTC. Zero counts as present.

| Series | API variable | Present / expected | Gap dates |
| --- | --- | ---: | --- |
| GFS 24 h | `temperature_2m_previous_day1` | 365 / 365 | None |
| GFS 72 h | `temperature_2m_previous_day3` | 365 / 365 | None |
| GFS 168 h | `temperature_2m_previous_day7` | 365 / 365 | None |
| ERA5 reference | `temperature_2m` | 365 / 365 | None |

All four series were present together on 365 dates. Open-Meteo returned
different grid coordinates for GFS (21.145462, 72.77344) and ERA5 (21.25,
72.75). ERA5 is a reanalysis. This check establishes availability at
the requested valid times only. It does not establish forecast accuracy,
station-level agreement or future archive availability. The check stored
no downloaded temperature values in the examples.

Sources include [Open-Meteo](https://open-meteo.com/), NOAA GFS and
Copernicus ECMWF ERA5. See [Open-Meteo terms and attribution](https://open-meteo.com/en/terms).
