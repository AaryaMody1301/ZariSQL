# Phase 01 · Reproduce the 2025 collections

The [tables](../data/phase01/tables/) contain three independent daily
calendars. Only the Surat table uses archived forecasts and reanalysis.
[Weather data by Open-Meteo.com](https://open-meteo.com/), NOAA NCEP and
Copernicus C3S / ECMWF, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See [upstream credits and changes](../data/README.md).
Both plants and all pilot textiles are synthetic. The
[layout 2 Surat panel](../artwork/phase02/surat-2025.png) uses this archive.

## Offline replay

Use the [locked Python setup](../README.md#reproducible-setup). These
commands use the bundled inputs on Linux or Windows. In PowerShell,
`& $python` can replace `python` as in the setup instructions.

```sh
python -B -m tools.phase01 --snapshot data/snapshots/surat-2025.json.gz --out build/phase01
python -B -m tools.phase01 --synthetic --out build/synthetic
python -B -m pytest -q -p no:cacheprovider -W error tests/test_surat.py tests/test_fetch_weather.py tests/test_input_metrics.py tests/test_phase01.py
```

The [offline builder](../tools/phase01.py) validates complete, unique
calendar keys and the pilot domains, then sorts by date. It re-reads
both formats and checks every row before publishing a staged directory
by rename. Repeat a command to check the same files. Use a new output
path when the inputs change. A bad or missing snapshot is an error.
Only `--synthetic` selects the labelled pilot fallback, whose manifest
marks real coverage pending.

The builder computes each input checksum from the same bytes it parses.
If a refresh replaces the snapshot while a build is running, the manifest
still identifies the version used for the tables. Both the gzip file and
its expanded contents are limited to 4,000,000 bytes. The synthetic
fallback checks the pilot CSV against its canonical encoding.

| Output | Contents |
| --- | --- |
| [Manifest](../data/phase01/manifest.json) | Source identity, exact requests, retrieval times, returned grids, units, changes and SHA-256 file checksums |
| [Coverage](../data/phase01/reports/coverage.json) | Per-field valid and null counts, sums in stored units, matched days, common overlap, weather gaps and strict seven-day wins |
| [Weather SQL](../data/phase01/reports/weather_metrics.csv) | Year and each month, by lead and cohort |
| [Factory SQL](../data/phase01/reports/factory_metrics.csv) | Matched and full-cohort rates for both plants, with denominators and status |
| [Repair evidence](../data/phase01/reports/erasure.json) | Two erased dates per plant and the remaining sums and counts on each axis |

The primary key is `(series, date)`. The filename identifies the series.
UTF-8 CSV uses LF, a header, ISO dates and decimal integers. An empty
measurement represents a source null. Parquet uses date32 and nullable
int16 columns in the same order, one row group and Zstandard level 3.
Zero is a measured value. An erasure is introduced only after export in
the repair experiment. Calendar padding never becomes a source row.

## Optional acquisition

The [fetcher](../tools/fetch_weather.py) is a separate, explicit network
step. The following example uses a new snapshot path and keeps the cache
in the user's home directory by default.

```sh
python -B -m tools.fetch_weather --snapshot build/surat-refresh.json.gz
python -B -m tools.phase01 --snapshot build/surat-refresh.json.gz --out build/refreshed
```

A cold run makes 24 sequential monthly requests before retries. Each
has a 25-second timeout and a 128,000-byte body limit. Transient network
errors and HTTP 500, 502, 503 and 504 get at most two retries.
An HTTP 429 stops the run. Wait for quota recovery before retrying.
Completed months remain under `~/.cache/zarisql/surat`. A rerun uses them
without contacting the service. To request a new vintage use a fresh
`--cache` directory. The cache and complete snapshot use atomic file
replacement. A refresh can differ from the [checked-in snapshot](../data/snapshots/surat-2025.json.gz).

The free endpoint is for non-commercial use. Review the
[terms](https://open-meteo.com/en/terms), [pricing](https://open-meteo.com/en/pricing)
and [attribution requirements](https://open-meteo.com/en/licence) before
refreshing. At retrieval the limits were below 600 calls per minute,
5,000 per hour, 10,000 per day and a 300,000 monthly allowance.
Long requests can count as multiple calls. No account, API key or paid
endpoint is used. API access terms and weather data licensing are
separate from the project code.

## Surat alignment and precision

[Open-Meteo](https://open-meteo.com/) supplies two responses per month
at the requested point **21.17° N, 72.83° E**. Each request uses GMT,
Celsius and the same inclusive month boundaries. The compressed snapshot
is a JSON array of HTTP metadata and raw response objects. The URLs pin
one model per request. The endpoints accepted the exact identifiers and
returned the requested hourly series. The captured responses omit a
model name, so the manifest records `returned_model` as null. The
[adapter](../tools/surat.py) checks model and date echoes when present.

| Source and requested model | Returned point | Elevation | Fields |
| --- | --- | ---: | --- |
| [Previous Runs](https://open-meteo.com/en/docs/previous-runs-api), NOAA `gfs_global` | 21.145462° N, 72.77344° E | 17 m | `temperature_2m_previous_day1`, `temperature_2m_previous_day3`, `temperature_2m_previous_day7` |
| [Historical Weather](https://open-meteo.com/en/docs/historical-weather-api), `era5` | 21.25° N, 72.75° E | 17 m | `temperature_2m` |

The city point is the request location. The returned grids differ. The
adapter rejects coordinates more than 0.25° away on either axis and
changes of grid or elevation within one model. This tolerance is a local
validation choice. ERA5 is a reanalysis estimate. The comparison includes
grid differences and cannot measure agreement with a local station.

The adapter builds all Gregorian dates first, then joins **09:00 UTC
(14:30 IST)** by timestamp. This is forecast valid time. The lead labels
are the provider's fixed offsets and give no exact issuance timestamp.
Every expected monthly request must be present once. Invalid units,
unequal arrays, duplicate keys or hours, out-of-month stamps and non-hour
timestamps fail. Omitted hours are counted. A missing target hour leaves
`missing_target_hour` and a provider null leaves `source_null` in the
gap report. No nearest-hour substitution or interpolation occurs.

The canonical columns in order are `date`, `forecast_24h`, `forecast_72h`,
`forecast_168h`, `reference`. The four measurements map by position to
the [pilot fields](FORMAT.md#surat-weather). The raw decimal tokens must
be finite and within −100 to +100 °C before rounding. Round to 0.1 °C
with decimal ties away from zero, then store signed integer tenths.
For example, −1.25 °C becomes −13. Source values remain unchanged in
the snapshot.

### What the errors measure

[SQL](../tools/input_metrics.py) forms integer errors as forecast minus
reference. Each `paired` row needs that lead and the reference. Each
`common` row requires all four measurements. Compare leads only on the
latter. For n valid pairs the MAE is the sum of absolute errors divided
by 10n. RMSE is the square root of the mean squared error divided by 10.
Bias uses the signed sum divided by 10n. The maximum uses the largest
absolute error divided by 10. The MAE change is relative to 24 hours on
the same dates, computed before rounding to four decimal places.
Zero pairs produce `unavailable_no_pairs` and blank statistics.

On the [2025 Open-Meteo series](https://open-meteo.com/) all 365 dates
were common. The [monthly and annual results](../data/phase01/reports/weather_metrics.csv)
give the following year-specific estimates in °C.

| Lead | Pairs | MAE | RMSE | Bias | Maximum absolute error | MAE change vs 24 h |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 24 h | 365 | 2.0655 | 2.5051 | +1.7279 | 5.9 | Baseline |
| 72 h | 365 | 2.0326 | 2.5360 | +1.5367 | 6.7 | −0.0329 |
| 168 h | 365 | 2.1899 | 2.8165 | +1.5586 | 8.4 | +0.1244 |

The seven-day forecast was strictly closer to ERA5 than both shorter
leads on 113 dates. On January 7 the three forecasts were 28.9, 29.4
and 26.8 °C against 25.8 °C. Ties do not count. This sample supports
no general forecast ranking.

## Synthetic plants

Each plant's local business date has `units_produced`, `units_inspected`,
`units_rejected` and `downtime_minutes`. Unit counts range from 0 to
4,094 and downtime from 0 to 1,440. Each inspected unit comes from that
day's production and each rejection comes from that day's inspections.
The validator therefore enforces produced ≥ inspected ≥ rejected among
known counts. Delayed or repeated inspections would require a different
cohort definition. Daily summaries cannot establish a sequence of events.

The [generator](../tools/plants.py) reads its version and seed from a
separate [provenance file](../data/provenance/factory_2025.json). It checks
the supported version, both plant names, the integer seed, the year 2025
and a nonempty cohort description. Duplicate JSON keys are rejected.

At plant A the first two days' rejections are concentrated on day one.
Plant B spreads them in proportion to inspections. Every month's matched
totals agree between plants, but the daily exceptions differ.

- January is complete. On January 1–2 plant A has 10/100 and 0/900
  rejects, while B has 1/100 and 9/900. January 31 has zero inspections.
  Both plants have 290/29,000 = **1%** for January. Averaging A's 30
  defined daily percentages would give **1.2667%**.
- February has 28 shutdown dates. A zero inspection denominator gives
  `unavailable_zero_inspections`. A cohort with no pairs gives
  `unavailable_no_pairs`.
- March 15 lacks inspections and March 18 lacks rejections. Each field
  has 30 values, with 29 dates in common. SQL sums both fields only on
  those same dates, giving 344/34,400 = **1%** for the available cohort.
  The full-month rate is `unknown_incomplete_cohort`. May 18 lacks
  production and November 24 lacks downtime. These last two gaps do not
  change the inspection cohort.
- The matched year has 3,821 rejections over 382,100 inspections on
  363 dates per plant. The full-year rate remains unknown. Independent
  marginal sums would incorrectly include March 15's 19 rejects and
  March 18's 700 inspections.

The repair demonstration retains ordinary controls before erasing
January 2 and March 15. For each plant the builder starts a fresh
[recovery worker](../tools/plant_worker.py) with Python isolation enabled.
After importing the calendar adapter and core, the worker blocks Python
file opens. It receives only masked rows and 43 month and day groups on
standard input. A null row marks an erasure. A null field inside a row
remains a source null. The parent compares the results with the withheld
dates after the worker exits.

The March inspection residual is (0, 0), a proven null. Plant A's January 2
rejection residual is (0, 1), a proven zero. The [replay tests](../tests/test_phase01.py)
inspect the worker input, verify that opening the recipe fails and repeat
the deductions independently.
