# ZariSQL

ZariSQL explores which SQL results can still be proven when parts of a dataset are missing.

**Day 2 of 5 · Visible PNGs.** Each flower carries one day of synthetic data.
Four petals hold four measurements in a 12 × 31 calendar. The gold borders
carry the sum and number of known values for each field by month and by
day of the month.

[![Synthetic Surat weather in indigo and teal, with a gold border and paisley pallu](artwork/preview-lagoon.png)](artwork/surat-2025.png)

Open the original [2025 weather](artwork/surat-2025.png),
[2025 factory](artwork/factory-2025.png) or [2024 leap-year weather](artwork/surat-2024.png)
panel at full resolution. The [maroon preview](artwork/preview-lac.png)
and [8× close-up of January 1](artwork/motif.png) are for viewing.
Independent decoding remains a Day 3 test.

For example, the [2025 factory calendar](data/synthetic_manufacturing_2025.csv)
records zero units produced on January 5 and leaves production blank on
January 9. January has 31 dates, 30 known production values and a sum of
36,198 units. Counting the blank as zero would change the denominator.

## Run offline

Use Python 3.12 or newer from the repository root. The prepared Cloud
environment includes Pillow and the test tools. In a fresh environment,
install them once with `python -m pip install -r requirements-dev.txt`.
CSV generation and validation use only the standard library.

```sh
python -m zarisql validate
python -m zarisql.weave
python -m pytest -q
```

Weaving reads the synthetic CSVs in [data/](data/) and replaces six PNGs
under [artwork/](artwork/). To use a separate directory, run
`python -m zarisql.weave --data data --out samples`.
To regenerate the four source CSVs and their controls, run
`python -m zarisql generate`. Validation only reads those files.

## Inspect the results

- [Format and field definitions](docs/FORMAT.md) specify integer units, nulls, calendar padding, erasures, pixel anchors, checks and gold borders.
- [Feasibility results](docs/STATUS.md) record measured sizes, visual inspection, offline checks and the separate Day 1 Open-Meteo coverage audit.
- [Control totals](data/synthetic_controls.csv) list every monthly, day-of-month and annual sum and count.

All example values are synthetic. The optional command
`python tools/check_open_meteo.py` contacts Open-Meteo to count available
Surat timestamps. It leaves the CSVs untouched.
