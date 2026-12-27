# ZariSQL

ZariSQL explores which SQL results can still be proven when parts of a dataset are missing.

**Day 1 of 5 · Data contract.** The two synthetic examples use the same 12 × 31
calendar. Each date carries four integer measurements. The controls preserve
both the sum and the number of known values, separately for each field.

For example, the [2025 factory calendar](data/synthetic_manufacturing_2025.csv)
records zero units produced on January 5 and leaves production blank on
January 9. January has 31 dates, 30 known production values and a sum of
36,198 units. Counting the blank as zero would change the denominator.

## Run offline

Use Python 3.12 or newer from the repository root. Generation and validation
use the standard library. Check the included files before regenerating them.

```sh
python -m zarisql validate
python -m zarisql generate
python -m zarisql validate
python -m pytest -q
```

Both commands accept a directory argument. For example, `python -m zarisql
generate examples` writes fresh files under `examples/`, and `python -m zarisql
validate examples` checks them without writing. Generation replaces the five
named CSVs in the chosen directory. The default is [data/](data/).

The prepared Cloud environment has the test tools. In a new environment,
install them once with `python -m pip install -r requirements-dev.txt`.
The tests use local fixtures, including for the weather coverage calculation.

## Inspect the results

- [Format and field definitions](docs/FORMAT.md) describe integer units, nulls, calendar padding, erasures and the planned gold borders.
- [Day 1 results and five-day progress](docs/STATUS.md) record the measured file sizes, offline checks and Open-Meteo coverage.
- [Control totals](data/synthetic_controls.csv) list every monthly, day-of-month and annual sum and count.

All example values are synthetic. The optional command
`python tools/check_open_meteo.py` contacts Open-Meteo to count available
Surat timestamps. It leaves the CSVs untouched.
