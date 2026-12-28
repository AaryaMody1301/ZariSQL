# ZariSQL

ZariSQL explores which SQL results can still be proven when parts of a dataset are missing.

**Day 5 of 5 · PASS.** The [feasibility report](docs/FEASIBILITY.md)
recommends **GO for owner review of the core**. All results below use
synthetic data.

Each flower represents one day in a 12 × 31 calendar. Its four petals
hold four measurements. The gold borders record sums and counts by month
and day of the month. Those controls can prove some answers even when
individual flowers are gone.

- Erase [all of July](artwork/day04/surat-2025-july.png) and July 10's
  24-hour forecast is still recoverable at **32.4 °C**.
- Erase [four different positions](artwork/day04/four-a.png) and the
  forecast mean is **32 °C**. Whether any of the four reached **34 °C**
  remains unknown. Two valid completions give opposite answers.
- The factory's July reject rate remains **487 / 38,276 = 1.2723%**
  after losing two June and two July dates. July 10's rate is unknown.

[![Synthetic Surat weather in indigo and teal, with a gold border and paisley pallu](artwork/preview-lagoon.png)](artwork/surat-2025.png)

Open the original [2025 weather](artwork/surat-2025.png),
[2025 factory](artwork/factory-2025.png) or [2024 leap-year weather](artwork/surat-2024.png)
panel at full resolution. The [maroon preview](artwork/preview-lac.png)
and [8× close-up of January 1](artwork/motif.png) are for viewing.
Only full panels have the complete pixel map.

For example, the [2025 factory calendar](data/synthetic_manufacturing_2025.csv)
records zero units produced on January 5 and leaves production blank on
January 9. January has 31 dates, 30 known production values and a sum of
36,198 units. Counting the blank as zero would change the denominator.

## Run offline

Use Python 3.12 or newer from the repository root. The isolated pilot
runs on Linux with `libseccomp.so.2`. Install the dependencies once.

```sh
python -m pip install -r requirements-dev.txt duckdb==2.0.1 pyarrow==27.0.0
```

For the short demo run `python -B -m tools.day05 --demo`. To repeat the
**entire experiment** and print the evidence as JSON, run

```sh
python -B -m tools.day05
```

This command decodes fresh panels, runs the SQL examples, checks withheld
factory data, repeats the blind and recovery trials and measures the four
calendars. See the [saved run](docs/day-05.json). Python's SQLite works
when DuckDB is absent. Without PyArrow the report flags the omitted Parquet
comparison. Neither command contacts a weather service.

### Individual checks

CSV generation and validation use only the standard library.

```sh
python -m zarisql validate
python -m zarisql.weave
python -m zarisql.decode artwork/surat-2025.png > decoded.json
python -m pytest -q
```

Weaving reads the synthetic CSVs in [data/](data/) and replaces six PNGs
under [artwork/](artwork/). To use a separate directory, run
`python -m zarisql.weave --data data --out samples`.
To regenerate the four source CSVs and their controls, run
`python -m zarisql generate`. Validation only reads those files.

The [reader](zarisql/decode.py) accepts a single panel. Its JSON contains
the normalized integers, a field-by-field evidence map and the surviving
border totals. Check the exit code before using the rows. Zero means the
panel passed all checks, 1 indicates damaged evidence and 2 indicates a
file, header or calendar error. See the [output contract](docs/FORMAT.md#reader-output).

## Reproduce the recovery experiment

On the prepared Linux host with `libseccomp.so.2`, run

```sh
python -B -m tools.day04 --out /tmp/zarisql-day04
```

This command emits a JSON report and saves damaged PNG examples under the
chosen directory. The [saved run](docs/day-04.json) includes all single-date
and monthly grid trials, July panel results, missing and contradictory
controls, and a separate weighted comparison. The [numeric solver](zarisql/recovery.py)
needs only Python. Use the [examples](docs/RECOVERY.md#inspect-a-repair)
to inspect its decisions.

## Reproduce the blind experiment

On the prepared Linux host with `libseccomp.so.2`, run

```sh
python -B -m tools.day03 --seed 310742
```

The harness stages one renamed image per reader process, compares the
answers after exit and measures the four Day 1 calendars. Pass a different
seed for new synthetic calendars. The ordinary reader needs only Python
and Pillow. The benchmark uses PyArrow when present and records its absence
otherwise. See the [run report](docs/day-03.json) and
[isolation limits](docs/STATUS.md#day-3-blind-decoding).

## Inspect the results

- [Format and field definitions](docs/FORMAT.md) specify integer units, nulls, calendar padding, erasures, pixel anchors, checks and gold borders.
- [Pilot decision](docs/FEASIBILITY.md) explains the SQL evidence, tight bounds, storage costs and limits.
- [Session log](docs/STATUS.md) records measured sizes, visual inspection, offline checks and the separate Day 1 Open-Meteo coverage audit.
- [Control totals](data/synthetic_controls.csv) list every monthly, day-of-month and annual sum and count.

All example values are synthetic. The optional command
`python tools/check_open_meteo.py` contacts Open-Meteo to count available
Surat timestamps. It leaves the CSVs untouched.
