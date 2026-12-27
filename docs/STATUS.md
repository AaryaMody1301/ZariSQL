# ZariSQL feasibility status

**Day 2 passed.** Both profiles have a visible PNG and a [pixel specification](FORMAT.md#pixel-map).
The next prompt is `Day_03_Blind_Decoder.txt`. No independent round trip has been run.

| Day | Question | Status |
| --- | --- | --- |
| 1 · Data | Can both profiles represent complete years with unambiguous units and missingness? | Passed |
| 2 · Artwork | Can a visible textile carry the fields and controls? | Passed spot checks |
| 3 · Independent decoding | Can a separate reader extract previously unseen values? | Pending |
| 4 · Recovery | Which missing values are determined and which remain ambiguous? | Pending |
| 5 · SQL and decision | Which query results are provable? Should work proceed, change or stop? | Pending |

## Day 1 · Measured synthetic files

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

### Day 1 verification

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

### Separate Open-Meteo availability check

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

## Day 2 · Visible geometry

**PASS on the Day 2 criteria.** The base on `codex/day-01-data-contract`
was `f7e19e6ac231394b31155ffedc71d375c3296e70`. All 50 Day 1 tests passed
again before the artwork work began. Compare this milestone with that base
using `git diff --stat f7e19e6 HEAD` at the Day 2 commit.

### Changes and compatibility

- [stitches.py](../zarisql/stitches.py) packs the header, daily fields and gold controls. The existing source validator in [contract.py](../zarisql/contract.py) is now public so direct packing and calendar construction enforce identical limits.
- [textile.py](../zarisql/textile.py) draws the ornamental layer from the palette and padding positions alone. [weave.py](../zarisql/weave.py) places the exact sample windows last and saves the images.
- The Day 1 generator and all five CSVs are unchanged. The original integer ranges already fit. No clipping or pre-release data adjustment was necessary. The existing environment supplied Pillow 13.0.0, now pinned in [requirements-dev.txt](../requirements-dev.txt).
- The [README](../README.md) links the artwork. [FORMAT.md](FORMAT.md#pixel-map) specifies the visible bits, local checks, header, controls and erase boundaries. The three new test files cover [payloads](../tests/test_stitches.py), [pixels](../tests/test_weave.py) and [PNG output](../tests/test_weave_cli.py).

### Measured artwork

The first three files are the original opaque RGB panels. The last three
are presentation copies. The two 2025 profiles use distinct palette treatments.

| File | Subject and treatment | Pixels | Bytes |
| --- | --- | ---: | ---: |
| [surat-2025.png](../artwork/surat-2025.png) | Synthetic weather, lagoon teal | 5120 × 1920 | 1,582,761 |
| [factory-2025.png](../artwork/factory-2025.png) | Synthetic manufacturing, lac maroon | 5120 × 1920 | 1,432,874 |
| [surat-2024.png](../artwork/surat-2024.png) | Synthetic weather, leap year, lac maroon | 5120 × 1920 | 1,431,231 |
| [preview-lagoon.png](../artwork/preview-lagoon.png) | Weather 2025, full view | 1600 × 600 | 800,479 |
| [preview-lac.png](../artwork/preview-lac.png) | Manufacturing 2025, full view | 1600 × 600 | 840,487 |
| [motif.png](../artwork/motif.png) | Weather 2025, January 1, nearest-neighbor 8× | 1024 × 1024 | 37,394 |

### Technical verification

Run from the repository root with the prepared environment active.

```sh
python -m zarisql validate
python -m zarisql.weave
wc -c artwork/*.png
ruff check .
ruff format --check .
strace -f -qq -e trace=network -e signal=none -c python -m pytest -q
```

On Linux, the final command runs the entire offline suite under a network
system-call trace. The portable test command is `python -m pytest -q`.

- **91 tests passed, 0 failed, 0 skipped** across the 50 baseline and 41 new checks. The trace recorded no network calls. Both Ruff checks passed. No live data retrieval or paid services were used.
- Checks covered both profile headers, both January and day-31 control groups, signed sums, date-bound checks, four worked examples on the saved panels and two boundary cases rendered in memory. Leap day, padding, zero and source null remain distinct.
- Changing January 1 production or temperature changed pixels only inside that day and its two control blocks. Removing the entire tile erased its check without touching neighboring pixels. All 7 × 7 sampling windows are disjoint within a tile.
- An expanded palette test initially found color variation in unused petal positions on non-date diamonds. The inner ring now uses a fixed indigo thread. The same test passed across the full grid and border windows after regeneration.
- Re-rendering produced identical pixels in all six files. The PNG structure tests found only IHDR, IDAT and IEND chunks, without transparency or trailing data.

### Visual inspection

Both previews, the enlarged flower, a border detail and the February
leap-year region were inspected. At presentation size the gold repeats
sit on an indigo field with a contrasting three-paisley pallu. The
diagonal stitches are easiest to distinguish at high zoom. Decoration
was adjusted for petal symmetry and less crowded trim. This is a visual
review of digital artwork. Physical textile performance remains untested.

### Next step

No Day 2 blockers remain. Stop here. The pixel checks use selected known
values. Blind decoding of unfamiliar images and end-to-end round-trip
verification remain pending for `Day_03_Blind_Decoder.txt`. No recovery or
SQL result is claimed.
