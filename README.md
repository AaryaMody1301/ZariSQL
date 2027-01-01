# ZariSQL

ZariSQL explores which SQL results can still be proven when parts of a dataset are missing.

## Phase 05 evidence-aware SQL

Open **Basic** in the [local app](#phase-03-browser-decoder), erase the
four tiles and expand **SQL workspace**. Press **Run SQL** for the four-hole
mean. The borders prove **32 °C**. Switch to **Four holes · any ≥ 34 °C?**
and run again. The same evidence permits both answers. Select a date to see
the stitches and export the result with its supporting arithmetic.

Try **Monthly reject rate** on the two [synthetic plants](docs/SQL.md#factory-decisions).
Both report 1% in January, but only plant A has a day above 5%.
The [workspace guide](docs/SQL.md) covers matched dates, forecast errors,
editable local SQL and its limits. See the [offline checks](docs/STATUS.md#phase-05-evidence-aware-sql)
and [measured results](docs/phase-05.json).

## Phase 04 recovery lab

Open **Basic** in the [local app](#phase-03-browser-decoder). Erase July,
reset and erase the four June and July tiles. All 31 July days can come
back, yet four missing readings can change the answer to “Did any reach
34 °C?” Open **Reinforced W1** and repeat. The additional controls were
woven before the damage. See the [walkthrough and limits](docs/RECOVERY.md#layout-2-recovery-lab)
and [offline measurements](docs/phase-04.json).

## Phase 03 browser decoder

The [browser reader](docs/BROWSER.md) reads basic layout 1 and 2 PNGs
locally. Use Node 22.18+ and npm to build and serve the app from this checkout.
Python is only needed for the independent comparison.

```sh
cd web
npm ci --ignore-scripts --no-audit --no-fund
npm run build
npm run preview -- --host 127.0.0.1
```

Open `http://127.0.0.1:4173/ZariSQL/` at the port Vite prints. Select
**Choose PNG**, drop an original, or request a sample. Choose a date
and a petal to see its 12 stitches. CSV and JSON contain verified rows
in the original integer units. The reader flags missing or damaged
evidence. The lab provides a separate download for recovery findings.

**Anyone with a decoder can read the exported artwork.** Keep sensitive
data out of it. See the [offline comparison](docs/BROWSER.md#cross-language-test)
and [measured results](docs/phase-03.json).

## Phase 02 · Read a year from visible stitches

Download a **5120 × 1920** original and open it at full size. Find the month
on the left and the day across the top. Each flower holds four fields.
Its diagonal buds check that day's values. Gold borders hold each field's
sum and count by month and by day of the month.

| 2025 original PNG | North → east → south → west |
| --- | --- |
| [Surat weather](artwork/phase02/surat-2025.png?raw=1) | 24 h, 72 h and 168 h forecasts, then ERA5 reanalysis at 09:00 UTC |
| [Synthetic plant A](artwork/phase02/plant-a-2025.png?raw=1) | Produced, inspected, rejected, downtime in minutes |
| [Synthetic plant B](artwork/phase02/plant-b-2025.png?raw=1) | Same fields for a different fictional plant |

[![Read the four petals and stitch directions on January 1 in Surat](artwork/phase02/locator.png)](docs/FORMAT.md#day-flowers)

[Weather data by Open-Meteo.com](https://open-meteo.com/), NOAA NCEP and
Copernicus C3S / ECMWF under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
We selected one hour, rounded to tenths and drew the results.
See the [data credits](data/README.md), [Phase 01 inputs](docs/INPUTS.md),
[visible format](docs/FORMAT.md) and [verification log](docs/STATUS.md).
The [recovery engine](docs/CORE.md) runs on plain integer grids.

## Synthetic pilot

The original images and the SQL demonstration below use synthetic data.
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

For a quick check from the checkout with Python 3.12 or newer, run
`python -B -S -m tools.smoke`. The [two examples](tools/smoke.py)
recover 375 cents and the synthetic factory row `(51, 50, 3, None)`.
The final field is a recovered source null.

### Reproducible setup

The [development lock](requirements/dev.lock) includes the build
tools, test dependencies, DuckDB and PyArrow. It pins hashes for
CPython 3.12 on Linux x86-64 (glibc 2.28+) and Windows AMD64.
Download the wheels once on the target platform. The install, tests
and wheel build below work from that local cache. For a wheel build
alone, use [the smaller build lock](requirements/build.lock) in place
of `requirements-dev.txt`. The installed core has no dependencies.

On Linux, run from the repository root with `libseccomp.so.2` available
for the isolated pilot tests.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip download --require-hashes -r requirements-dev.txt -d .venv/wheels
python -m pip install --no-index --find-links=.venv/wheels --require-hashes -r requirements-dev.txt
python -m pip check
export PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python -B -S -m tools.smoke
python -m ruff check --no-cache .
python -m ruff format --no-cache --check .
python -B -m pytest -q -p no:cacheprovider -W error
python -m pip wheel --no-index --no-deps --no-build-isolation -w dist .
```

On Windows, use PowerShell. Native Windows skips the Linux seccomp
checks. Use Linux or WSL2 for the full isolated pilot replay.

```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip download --require-hashes -r requirements-dev.txt -d .venv/wheels
& $python -m pip install --no-index --find-links=.venv/wheels --require-hashes -r requirements-dev.txt
& $python -m pip check
$env:PYTHONHASHSEED = "0"
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD = "1"
$env:PIP_DISABLE_PIP_VERSION_CHECK = "1"
& $python -B -S -m tools.smoke
& $python -m ruff check --no-cache .
& $python -m ruff format --no-cache --check .
& $python -B -m pytest -q -rs -p no:cacheprovider -W error
& $python -m pip wheel --no-index --no-deps --no-build-isolation -w dist .
```

Install the built wheel in the desired Python environment with
`python -m pip install --no-index --find-links=dist zarisql-core==0.1.0`.
The [library example](docs/CORE.md#library-example) also works outside
the repository.

### Rebuild Phase 01 offline

Run these commands from the checkout after the locked setup above.
The first command checks the snapshot and rebuilds three CSV and Parquet
pairs, the manifest, coverage, SQL metrics and recovery evidence. The
second uses only synthetic sources. Each verifies an existing identical
output and refuses to replace a different collection.

```sh
python -B -m tools.phase01 --snapshot data/snapshots/surat-2025.json.gz --out build/phase01
python -B -m tools.phase01 --synthetic --out build/synthetic
```

The [separate acquisition command](docs/INPUTS.md#optional-acquisition)
is the only Phase 01 command that requests weather from the provider.

### Rebuild and read Phase 02 offline

With the locked setup, run from the checkout. The builder checks the
three bundled tables, draws each panel and compares the original and a
fresh PNG rebuilt from RGB pixels against the dates, values, nulls and
independently grouped controls. Rerun it to verify an identical directory.

```sh
python -B -m tools.phase02 --out build/phase02
python -B -m zarisql.decode build/phase02/surat-2025.png > build/surat.json
python -B -m zarisql.decode build/phase02/plant-a-2025.png > build/plant-a.json
python -B -m zarisql.decode build/phase02/plant-b-2025.png > build/plant-b.json
python -B -m pytest -q -p no:cacheprovider -W error tests/test_visible_format.py
```

The reader needs only one original PNG. Its [JSON contract](docs/FORMAT.md#reader-output)
distinguishes verified nulls, unreadable measurements and whole-tile losses.
The [saved measurements](artwork/phase02/verification.json) describe the
three published panels. The locator is a reading guide only.

### Pilot replay on Linux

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
controls, and a separate weighted comparison. The [numeric solver](zarisql/core/solver.py)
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

The separate Day 1 command
`python tools/check_open_meteo.py` contacts Open-Meteo to count available
Surat timestamps. It leaves the CSVs untouched.
