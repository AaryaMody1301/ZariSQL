# ZariSQL feasibility status

**Day 3 passed.** Across 12 blind synthetic calendars the reader matched
17,544 fields and their null masks with zero mismatches.
See the [results](#day-3-blind-decoding) and [machine-readable evidence](day-03.json).
The next prompt is `Day_04_Recovery_Test.txt`.

| Day | Question | Status |
| --- | --- | --- |
| 1 · Data | Can both profiles represent complete years with unambiguous units and missingness? | Passed |
| 2 · Artwork | Can a visible textile carry the fields and controls? | Passed spot checks |
| 3 · Independent decoding | Can a separate reader extract previously unseen values? | Passed blind round trips |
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

### Day 2 handoff

Day 2 ended with checks on selected known values. Independent blind
decoding was deferred to the next session.

## Day 3 blind decoding

The base on `codex/day-01-data-contract` was
`894b5464e93718f4ef3df3c997c539745761ade0`, following [Day 1](https://github.com/AaryaMody1301/ZariSQL/pull/1)
and [Day 2](https://github.com/AaryaMody1301/ZariSQL/pull/2). The merged
tree matched `a4ac2a8` exactly. All 91 existing tests passed again.
To review the changes at the Day 3 tip, run `git diff --stat 894b546 HEAD`.

### What changed

- [pixels.py](../zarisql/pixels.py) checks the PNG container and the two-tone
  stitch windows. [decode.py](../zarisql/decode.py) validates the calendar,
  header, flower checks, codes and control groups. It returns normalized
  rows with a separate [evidence map](FORMAT.md#reader-output).
- [contract.py](../zarisql/contract.py) now exposes the existing per-field
  bounds to both row and control validation. Day 1 values, units, generator
  and files are unchanged. Day 2's renderer, artwork and wire format are
  unchanged.
- [day03.py](../tools/day03.py) creates holdouts and compares each answer.
  [reader_child.py](../tools/reader_child.py) enforces the handoff.
  [measure.py](../tools/measure.py) times the original tables. The
  [reader](../tests/test_decode.py), [harness](../tests/test_blind.py) and
  [comparison](../tests/test_measure.py) tests exercise these separately.

### Isolation and limits

The harness makes a fresh RGB image from raw pixels, saves it without
ancillary information and renames it to `input.png`. A new temporary
directory per image holds this file, the launcher, the three reader
sources and the Pillow runtime. The child starts with an empty supplied
environment, `-I -S -B`, an empty bytecode-cache prefix and no inherited
descriptors beyond the read-only image on stdin and two output pipes.
The parent supplies no CSV, example, original filename, seed, generator,
renderer, source table, answer key or previous image.

The trusted launcher preloads Python and Pillow dependencies and compiles
the three reader sources. Before executing any of those modules it installs
a Linux libseccomp allowlist. File opens, sockets and process creation are
denied. A probe must fail to reopen the image by name. The reader uses
only the pre-opened stream. A failed setup aborts the trial. The parent
waits for exit before comparing a typed answer against raw generated rows
and independently grouped totals.

This isolates the experiment on this Linux host. It trusts the launcher,
Python, Pillow, OS and shared field contract. It does not establish
security against hostile code or independence of the shared domain rules.
The everyday decoder runs without this harness. Checks detect damage and
cannot authenticate a deliberately rewritten, self-consistent panel.

### Run and results

**PASS.** From the repository root, the single command for holdouts, the
two one-field changes and the Day 1 comparison is

```sh
python -B -m tools.day03 --seed 310742 > docs/day-03.json
```

The initial reader was committed at `97e0b92` before building the holdout
generator. Two extra malformed-file probes then revealed that Pillow
could return pixels from an incomplete zlib stream or one with extra
bytes, even with valid chunk CRCs. The new regression tests failed on both.
Commit `a445b98` added a bounded check for exactly one complete stream.
The recorded run uses fresh seeds generated after that revision. No
reader changes followed. The generator, comparator and benchmark live
outside the reader.

| Check | Measured result |
| --- | --- |
| Intact calendars | 3 distinct seeds per profile per year, 12 total, both palettes |
| Dates | 4,386 including six leap days |
| Fields and per-field evidence | 17,544 exact matches, including 1,437 source nulls, 62 known zeros and 4,014 negative values |
| Gold controls | 2,064 matching signed sum and count pairs, 43 groups × 4 fields × 12 calendars |
| Header, date, field, mask and control mismatches | 0 |
| Additional one-field changes | 2 trials, each changed one field and two sums, no other differences from the expected answers |

One edit raised the January 1, 2025 72-hour weather forecast from 0 to 1
in tenths of °C. The other raised that date's downtime from 0 to 1 minute.
For each, only January and day-of-month 1 sums changed. The comparison
checks JSON types, dates, names, units, scales, all measurements and
evidence states, and each control. It counts missing or extra entries
and differing leaves. The command exits unsuccessfully on disagreement.

### Day 1 format comparison

All formats carried the same 1,462 synthetic rows with the same dates,
normalized integers and nulls. The CSV writer reproduced the Day 1 bytes
exactly. Every measured decode matched its source records. The figures
below are wall-clock milliseconds from this Cloud run, with no tracing.

| Calendar | Format | Bytes | Encode ms | Decode ms |
| --- | --- | ---: | ---: | ---: |
| Weather 2024 | CSV | 9,956 | 0.282 | 0.459 |
| Weather 2024 | PNG | 1,431,231 | 1,052.392 | 443.835 |
| Weather 2024 | Parquet | 5,081 | 0.731 | 1.936 |
| Weather 2025 | CSV | 9,929 | 0.369 | 0.477 |
| Weather 2025 | PNG | 1,582,761 | 950.230 | 415.371 |
| Weather 2025 | Parquet | 5,103 | 0.680 | 1.609 |
| Factory 2024 | CSV | 9,478 | 0.496 | 0.856 |
| Factory 2024 | PNG | 1,434,162 | 774.155 | 430.491 |
| Factory 2024 | Parquet | 5,035 | 0.479 | 1.474 |
| Factory 2025 | CSV | 9,450 | 0.530 | 0.512 |
| Factory 2025 | PNG | 1,432,874 | 1,170.490 | 458.020 |
| Factory 2025 | Parquet | 5,019 | 0.536 | 1.124 |

Each result is the median of three in-memory runs after one warm-up,
using `perf_counter_ns` on Linux x86-64 and Python 3.12.14. Timings vary.
Encoding starts with typed records. Decoding ends with typed records.
Disk I/O, process startup, the isolation handoff and answer comparison
are outside these timings.

- CSV uses Python's CSV module, a header, UTF-8, LF and empty nulls.
- PNG uses Pillow 13.0.0, RGB 5120 × 1920 and compression level 6.
  Weather 2025 uses lagoon, the other panels use lac. Encoding includes
  validation, artwork and controls. Decoding includes all checks and
  construction of the evidence map.
- Parquet uses PyArrow 27.0.0, date32, four nullable int16 columns, Zstandard
  level 3, one row group, no dictionary and single-threaded reading.

The four PNGs used 5,881,028 bytes together, about 151.5 times the
38,813 CSV bytes. Parquet used 20,238 bytes. CSV and Parquet sizes exclude
the separate controls file. The panels include artwork and redundant
checks. They provide a readable visual encoding at a substantial space cost.

### Verification and handoff

From the repository root with the prepared environment active, these
commands reproduce the checks. For the network traces, `-yy` resolves
the file descriptors and each trace goes to a separate temporary file.

```sh
python -B -m zarisql validate
ruff check --no-cache .
ruff format --no-cache --check .
git diff --check
strace -f -qq -yy -e trace=network -e signal=none -o /tmp/zarisql-tests.trace python -B -m pytest -q -p no:cacheprovider
strace -f -qq -yy -e trace=network -e signal=none -o /tmp/zarisql-holdouts.trace python -B -m tools.day03 --seed 310742
```

- **141 tests passed, 0 failed, 0 skipped.** Both Ruff checks passed.
  Header checks, mirrored and rotated images, invalid date markers,
  forbidden values with valid CRCs, corrupted stitches, partial controls,
  erasures, a misleading filename and a second file in one process were
  covered. An isolated test copy with the end-of-stream condition reversed
  failed the missing-trailer and intact-image tests as expected.
- `python -m zarisql.decode artwork/preview-lagoon.png` exited 2, emitted
  `unsupported_file` with the required 5120 × 1920 RGB dimensions and
  produced no rows. A damaged flower gave a nonzero exit with a per-field
  reason. No unreadable value became a source null.
- The network traces included 271 `sendfile` entries for the suite and
  3,794 for the experiment. Every source and destination resolved to a
  local file. Neither trace contained socket activity. The traced repeat
  matched the saved JSON after excluding timing fields. No live weather
  retrieval or paid service was used. Additional spending was ₹0.

No Day 3 blockers remain. Results apply to the synthetic version 1
panels and tested damage cases. No missing value was recovered and no SQL
claim was tested. The next prompt is `Day_04_Recovery_Test.txt`.
