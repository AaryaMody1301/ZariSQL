# ZariSQL status

**Phase 05 · PASS.** The [SQL workspace](SQL.md) reproduced all 15
Day 5 answers in offline Chromium. The four erasures preserve the
32 °C mean but leave the 34 °C threshold undecided. See the
[measured results](phase-05.json) and [verification](#phase-05-evidence-aware-sql).

**Phase 04 · PASS.** The [recovery lab](RECOVERY.md#layout-2-recovery-lab)
restored all 124 July fields. The basic four-hole examples preserved
identical pixels and opposite answers. W1 recovered all 16 missing
fields in each. See the [verification](#phase-04-recovery-lab) and
[14 measured cases](phase-04.json).

**Phase 03 · PASS.** The independent [browser reader](BROWSER.md)
decoded both profiles. [The recorded run](phase-03.json) matched
the Python reference and verified CSV for all six cases, with no
local-file requests after startup. See [verification](#phase-03-browser-decoder).

The [Phase 02 visible format verification](#phase-02-visible-format)
passed 368 offline tests. Each of the [three originals](../artwork/phase02/)
and its RGB-only rebuild matched all fields, dates and control pairs.
See the [layout specification](FORMAT.md) and [measured results](../artwork/phase02/verification.json).

The [Phase 01 verification](#final-phase-01-verification) passed 331
offline tests and reproduced all 11 published files.
See the [weather and manufacturing inputs](#phase-01-weather-and-manufacturing),
[data credits](../data/README.md), [Open-Meteo](https://open-meteo.com/),
[input guide](INPUTS.md) and [Phase 00 acceptance criteria](#frozen-v1-acceptance-table).
Earlier sections record the state at each historical checkpoint.

## Historical pilot checkpoints

**Day 5 passed. GO for core feasibility, subject to owner review.**
The [decision and demonstration](FEASIBILITY.md) and [saved run](day-05.json)
show why the monthly factory rate and four-hole forecast mean survive
while individual observations can remain unknown. All measurements use
synthetic records. See the [Day 5 checks](#day-5-sql-and-decision).

| Day | Question | Status |
| --- | --- | --- |
| 1 · Data | Can both profiles represent complete years with unambiguous units and missingness? | Passed |
| 2 · Artwork | Can a visible textile carry the fields and controls? | Passed spot checks |
| 3 · Independent decoding | Can a separate reader extract previously unseen values? | Passed blind round trips |
| 4 · Recovery | Which missing values are determined and which remain ambiguous? | Passed tested erasures and ambiguity proof |
| 5 · SQL and decision | Which query results are provable? Should work proceed, change or stop? | Passed · GO for the core |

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

Day 3 ended with the intact synthetic round trips and damage diagnostics.
It made no recovery or SQL claim.

## Day 4 recovery

**PASS.** The base on `codex/day-01-data-contract` was
`6475a945124a873686c80b56edfad7e640db14da`, the merge of [PR #3](https://github.com/AaryaMody1301/ZariSQL/pull/3).
The original 141 tests passed and the Day 3 command again matched all
17,544 fields, masks and 2,064 control pairs. Its JSON matched the
checked-in run except elapsed times. At the Day 4 tip, inspect the changes
with `git diff --stat 6475a94 HEAD`.

### Measured evidence

The [run report](day-04.json) counts fields, with each erased flower losing
four. **Zero silent wrong repairs** occurred in the executed comparisons.
Rows in the table are separate trials and can cover the same date.

| Experiment | Evidence and examples | Outcome |
| --- | --- | --- |
| Whole months on typed grids | 12 months × 2 profiles × 2 years | 48 trials, 5,848 of 5,848 recovered, including 16 source nulls |
| Single dates on typed grids | Every real date in the four calendars | 1,462 trials, 5,848 of 5,848 recovered, including 16 source nulls |
| All July flowers removed | [Weather 2024](../artwork/day04/surat-2024-july.png), [weather 2025](../artwork/day04/surat-2025-july.png), [factory 2024](../artwork/day04/factory-2024-july.png), [factory 2025](../artwork/day04/factory-2025-july.png) | 124 dates, all 496 fields recovered from columns, including 10 source nulls |
| July plus a failed column check | Day 10 border missing | 120 fields from columns, 4 from July's row in round two |
| July plus two failed columns | Days 10 and 11 borders missing | 116 recovered, 8 unresolved |
| Competing valid checks | July 10 weather, 324 versus 325 tenths | 1 inconsistent field withheld, 3 independently recovered |
| Failed flower check | One reflected stitch on July 10 | 4 damaged fields unresolved, 0 repairs |
| Four erased flowers | [Basic A](../artwork/day04/four-a.png) and [basic B](../artwork/day04/four-b.png) | Identical remaining pixels, 16 unresolved, 0 guesses |
| Optional reinforced copies | [Weighted A](../artwork/day04/weighted-a.png) and [weighted B](../artwork/day04/weighted-b.png) | 16 of 16 fields recovered in each |

The weather and 2025 factory July trials began with the Day 2 images.
The fourth used a new synthetic 2024 factory holdout (parent seed 4704)
to test nulls inside July. Every July tile, including its check, was
covered by an opaque solid fill across x = 128–4095 and y = 960–1087.
The parent reloaded the damaged file, copied only RGB pixels into a
renamed PNG and passed that single input through the [Day 3 isolation
procedure](#isolation-and-limits). All original rows, seeds and annual
controls stayed out of the reader and recovery calls. The parent checked
repairs against withheld records and independently regrouped the visible
controls after the isolated process exited.

Both basic witnesses satisfy every surviving constraint. For the first
weather field on June 10–11 and July 10–11, the residuals are 640 tenths
and two valid contributions per row. All four must average **32 °C**.
One completion reaches 34 °C and the other never does. The [derivation](RECOVERY.md)
shows why that threshold cannot be inferred and why a stalled algorithm
alone cannot establish ambiguity.

### Reinforcement cost and scope

After the basic experiment passed, the separate W1 trials added 252
bytes of control data in the right rail before erasing the same flowers.
The intact version 1 and reinforced PNGs were compared with the same
palette, dimensions and Pillow compression level 6.

| Witness | Basic bytes | Reinforced bytes | Additional PNG bytes |
| --- | ---: | ---: | ---: |
| A | 1,582,669 | 1,593,649 | 10,980 |
| B | 1,582,624 | 1,593,644 | 11,020 |

The extra day-weighted sums and validity counts resolve these two lost
positions per affected month. They require intact supplementary controls.
The experiment gives no general guarantee for three or more losses per
month. The original basic evidence remained unchanged.

### Reproduction and checks

From the repository root in the prepared Linux environment, the single
Day 4 command prints JSON and regenerates the eight damaged panels.

```sh
python -B -m tools.day04 > docs/day-04.json
```

The following checks include the Day 3 repeat, the numeric-only suite,
and separate traces for the full tests and the Day 4 experiment. The
trace files can be placed in any temporary directory.

```sh
python -B -m zarisql validate
python -B -m tools.day03 --seed 310742
python -B -m pytest -q tests/test_recovery.py tests/test_repair.py -W error
ruff check --no-cache .
ruff format --no-cache --check .
git diff --check
strace -f -qq -yy -e trace=network -e signal=none -o /tmp/zarisql-tests.trace python -B -m pytest -q -p no:cacheprovider
strace -f -qq -yy -e trace=network -e signal=none -o /tmp/zarisql-day04.trace python -B -m tools.day04
```

- **186 passed, 0 failed, 0 skipped.** Both Ruff checks passed. The
  3,256 trace entries for tests and 2,985 for Day 4 were local file
  copies. No socket activity, live retrieval, paid service or private
  data was involved. Additional spending was ₹0.
- A second run with `python -B -m tools.day04 --out /tmp/zarisql-day04`
  in a fresh output directory reproduced the JSON results and all eight
  PNGs. The saved basic A and B files also matched byte for byte.
- The [numeric solver](../zarisql/recovery.py) and [calendar adapter](../zarisql/repair.py)
  were exercised first and committed at `d5642c6`. An early numeric test
  caught the consistency check traversing control labels instead of gap
  coordinates. The same test passed after the implementation was fixed.
  Both modules are unchanged in the image trials.
- [Grid trials](../tools/grids.py), [damage trials](../tools/damage.py)
  and [the runner](../tools/day04.py) preserve the separation between
  observations and the comparison key. The basic image cases passed at
  `f88c493`. The optional [writer and comparison](../tools/reinforced.py)
  use a separate [reader](../zarisql/weighted.py) and [pair calculation](../zarisql/pairs.py).

No Day 4 blockers remain. The results require a readable file, known
erasure addresses and enough intact, reliable border evidence. Untested
damage patterns and missing controls can leave results unresolved. The SQL
decision was left for Day 5.

## Day 5 SQL and decision

**PASS · GO for the core, for owner review.** The base of
`codex/day-05-sql-and-decision` was
`b7866aa78830db520a1891e931f41804e3601c45`, the merge of
[Day 4](https://github.com/AaryaMody1301/ZariSQL/pull/4) on `main`.
At the Day 5 tip use `git diff --stat b7866aa HEAD`. The source CSVs,
artwork, format, decoder and Day 4 solver are unchanged.

### Changes and results

- [Queries](../zarisql/queries.py) load one report per in-memory SQL
  database. [Rectangle arithmetic](../zarisql/rectangle.py) checks
  numeric feasibility, bounds and witnesses. [The demo](../tools/day05.py)
  reads new evidence before consulting any comparison records.
- [FEASIBILITY.md](FEASIBILITY.md) explains the decision and [day-05.json](day-05.json)
  records 15 answers, their support, the independent factory comparison,
  the earlier trials and all 12 format measurements. The [README](../README.md)
  gives the setup and short command.
- For synthetic Surat, the direct and uniquely repaired forecasts were
  30.2 and 32.4 °C. The four-hole mean was 32 °C. Testing every integer
  in the domain gave 1,361 possibilities from −36 to 100 °C. The 34 °C
  question stayed unknown. Contradictory deductions of 324 and 335
  tenths returned `INVALID`.
- Synthetic factory July gave 487 / 38,276 = 1.2723% both intact and
  damaged. Two missing July pairs accounted for 41 rejections and 3,219
  inspections. Their daily allocation remained unknown. All five
  independent paired-count checks matched, including the shutdown and
  each direction of source null.
- [Measurements](../tools/measure.py) matched all 1,462 dates in each
  format. CSV, PNG and Parquet used 38,813, 5,881,028 and 20,238 bytes
  respectively. Restoring the ornament under the gold controls saved
  84,700 PNG bytes across the four calendars. See the [timing table](FEASIBILITY.md#what-the-gold-borders-cost).

### Reproduction

The single command for the experiment after [setup](../README.md#run-offline)
is `python -B -m tools.day05`. The untraced run supplied the saved timings.
Linux x86-64 used Python 3.12.14, Pillow 13.0.0, DuckDB 2.0.1, SQLite
3.53.1, PyArrow 27.0.0, pytest 9.2.0 and Ruff 0.17.8. The following checks
ran from the repository root. `TMPDIR` was a writable scratch directory
outside the checkout.

```sh
export TMPDIR=/workspace/scratch
python -B -m zarisql validate
python -B -m tools.day03 --seed 310742 > "$TMPDIR/day03.json"
python -B -m tools.day04 --out "$TMPDIR/day04" > "$TMPDIR/day04.json"
python -B -m tools.day05 --demo
python -B -m tools.day05 > "$TMPDIR/day05-final.json"
PYTHONNOUSERSITE=1 python -B -m tools.day05 > "$TMPDIR/day05-fallback.json"
python -m ruff check --no-cache .
python -m ruff format --no-cache --check .
git diff --check
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/day05.trace" python -B -m tools.day05 > "$TMPDIR/day05-traced.json"
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/tests.trace" python -B -m pytest -q -p no:cacheprovider -W error
```

On this host the two optional packages were in the user site. Disabling
it exercised SQLite and the missing-Parquet path. To exercise the numeric
core alone without site packages, the image reader or any PNG, run

```sh
python -B -S - <<'PY'
from tools.grids import grid_trials
from zarisql.contract import FIELDS
from sys import modules
for name in FIELDS:
    for year in (2024, 2025):
        print(grid_trials(name, year))
assert 'PIL' not in modules and 'zarisql.decode' not in modules
PY
```

The plain grids recovered 5,848 of 5,848 fields in each series of
month and single-date trials. All 186 baseline tests passed before the
changes. The Day 3 rerun matched the saved output except timings. The
Day 4 rerun matched the saved JSON and all eight PNGs byte for byte.
The final experiment repeated 12 blind reads, two one-field edits and
all 496 July repairs, with zero comparison errors.

### Tests and decision

- **208 passed, 0 failed, 0 skipped.** The new [SQL cases](../tests/test_queries.py),
  [exhaustive small domains](../tests/test_rectangle.py) and [fresh PNG
  tests](../tests/test_day05.py) add 22 tests. Both Ruff checks and the
  whitespace check passed. The baseline run reported an unrelated AnyIO
  plugin deprecation warning. The strict run disabled third-party pytest
  plugin autoload and treated warnings as errors.
- The network traces contained only local `sendfile` calls, 4,882 for the
  tests and 8,405 for the experiment. No socket activity or live weather
  retrieval occurred. Additional spending was ₹0. The traced replay matched
  the saved evidence except timings. The SQLite replay matched every answer,
  independent check, recovery result and shared file size. It flagged all
  four unavailable Parquet cases. The primary run skipped none.
- The first factory contradiction test exposed a false `VERIFIED` result
  when the remaining totals required 42 rejects from only 20 inspections.
  The query now checks joint feasibility of numeric margins, including
  ordered factory counts. Two further tests exposed incorrect status labels.
  An inferred null that changes eligibility now requires `RECOVERED`. Full
  monthly controls can certify `VERIFIED` even when a daily repair was also
  possible. All three regression tests passed after the corrections.

**Decision flags.** Synthetic weather only. The historical availability
check does not establish forecast performance. Parquet was measured.
Codex visually inspected the [teal](../artwork/preview-lagoon.png) and
[maroon](../artwork/preview-lac.png) previews and the [close-up](../artwork/motif.png).
The flower grid and ornamental borders were distinct at presentation
size. There is no recorded human approval.

No pilot blocker remains. The result is limited to the tested templates,
small calendars and readable panels. Missing controls can still prevent a
conclusion. The only next step is owner review of the recommendation.
If accepted, the owner can select `Phase_00_Core_and_Baseline.txt` separately.
Day 5 ends the feasibility experiment.

## Phase 00 core and baseline

The owner approved GO after the five pilot checkpoints. This selects the
core build. All five historical sections above describe the evidence and
decisions at the time. [PR #5](https://github.com/AaryaMody1301/ZariSQL/pull/5)
on `main` supplied the clean base `9a7423e106fe1a76761f6e07be016a2469015a05`.
The measured code on `codex/phase-00-core-and-baseline` is
`7290c3f3b22daa66f8c32816eba5f9a4168b665a`. The remaining diff covers
documentation and saved measurements. Use `git diff --stat 9a7423e 7290c3f`
for the implementation and `git diff --stat 9a7423e HEAD` at the Phase 00 tip
for the full change.

### Decision log

| Evidence reviewed | Decision |
| --- | --- |
| [Day 1](#day-1--measured-synthetic-files) covered both profiles, leap dates, zero, padding and per-field nulls. The [separate data check](#separate-open-meteo-availability-check) found all four series at 365 target instants but retained no values. | Keep integer storage and independent valid counts. Weather acquisition and actual paired coverage remain a separate milestone. |
| [Day 2](#measured-artwork) produced three panels and three views. Codex inspected both palettes and the detail. | Keep the pixel layout and examples. Approval to build the engine does not record a human art review. |
| [Day 3](day-03.json) decoded unfamiliar calendars in isolation. | Preserve the reader and its process boundary. Hand the solver only checked, masked evidence. |
| [Day 4](day-04.json) demonstrated recoverable months and two identical basic images with different completions. | Reuse singleton deductions and exact W1 arithmetic. Require explicit W1 evidence. Check disagreements before publishing a repair. |
| [Day 5](day-05.json) proved some aggregates even when constituent days were unknown. CSV and Parquet were smaller on the pilot. | Keep query proofs in SQL and domain constraints in adapters. No storage advantage or universal recovery claim follows. |

[The core contract](CORE.md) documents a bounded field, integer scale,
structural padding, three-valued source-null flags, surviving sums and
counts, weighted moments, evidence traces and rollback. The engine is a
dependency-free wheel. The [table and reader adapters](../zarisql/repair.py)
supply identical field grids to it. The [W1 trial](../tools/reinforced.py)
still checks proposed completions independently. No raw rows, answer
vectors, seed, image library, forecast client, database or UI is packaged.

### Frozen v1 acceptance table

These are release criteria. Pilot observations and Phase 00 checks are
listed separately from work still required.

| Area | Evidence required for v1 | Position after Phase 00 |
| --- | --- | --- |
| Surat weather | A complete 2025 calendar at 09:00 UTC with traceable GFS 24/72/168-hour forecasts and ERA5 reference, signed tenths, explicit gaps, per-horizon and common paired counts, checked errors and denominators. Label reanalysis and synthetic examples clearly. | Synthetic calendars pass. Actual source permissions, acquisition, overlap, missing reasons and forecast metrics remain pending. |
| Synthetic manufacturing | Enforce produced ≥ inspected ≥ rejected for known counts and the downtime limit. Demonstrate equal aggregate rates with different daily outcomes, matched inspections, source nulls and zero denominators. | Pilot calendars and the paired July rate pass. Expanded plant examples and normalized exports remain pending. |
| Independent decoding | Decode unknown, renamed and metadata-stripped images solely from visible pixels. Match all checked fields and surviving controls, reject corrupt evidence and verify shared vectors independently in the browser. | Isolated Python reader and two input paths pass. Browser work remains pending. |
| Recovery | Preserve the 31-versus-4 example, leap and ordinary years, every single-date and full-month loss, missing controls, damaged cells, conflicting totals, W1 and ambiguity witnesses. Require zero silent wrong repairs or false certainty on tested cases. | Pilot regressions pass. Broader damage and cross-runtime tests remain pending. |
| SQL evidence | Give each supported result a scope, unit, status, coverage, method, assumptions, support and relevant numerator and denominator. Demonstrate VERIFIED, RECOVERED, BOUNDED, UNKNOWN, INVALID and UNSUPPORTED. Reject lost overlap, distinguish null and zero and verify against independent examples. | All 15 pilot answers retained. Expanded templates, independent SQL checks and interactive evidence remain pending. |
| Fair comparison | Match keys, sort, precision, units and null masks across CSV, Parquet, basic and reinforced PNG. Check equivalent answers before measuring payload, serialized bytes, control overhead, write/read, SQL import, query and total times. Report warm-up, repeats, median, p95, environment and omissions. | Pilot measured four small calendars. The complete matched matrix remains pending. |
| Multi-panel scale | Use 1, 10 and 100 synthetic sites for 365, 3,650 and 36,500 site-days in 2025. Count actual panel decodes independently, repeat at least one scale for both profiles, check identity, duplicates, omissions and cross-panel SQL against CSV and Parquet. Report actual and skipped cases. | No multi-panel scale result yet. A logical row count cannot establish a panel decode. |
| Offline use | Exercise both domains, replacement and reset, keyboard and reduced motion, corrupt input, offline reload and browser smoke checks without hidden answers or external calls. | The standalone engine runs offline. Exhibition, browser and release review remain pending. |

### v1 plan

| Phase | Deliverable |
| --- | --- |
| 00 | This baseline, pure engine, two adapters and release regressions |
| 01 | Separate weather acquisition and coverage, synthetic manufacturing cases and normalized exports |
| 02 | Final visible format, profile descriptors and versioned controls |
| 03 | Independent browser decoding on unseen images |
| 04 | Recovery experiments, ambiguity and weighted-control parity |
| 05 | Evidence-aware SQL for both domains |
| 06 | Two accessible offline demonstrations |
| 07 | Ten-panel collection, verified combined results and CSV weaving |
| 08 | Fair comparisons, measured scale, quality checks and documented shortfalls |
| 09 | Evidence-based SHIP or HOLD review, with publication separate |

### Measurements and checks

| Measure | [Pilot 9a7423e](phase-00-baseline.json) | [Phase 00 7290c3f](phase-00-run.json) |
| --- | ---: | ---: |
| Tracked Python files in `zarisql`, `tools` and `tests` | 41 | 51 |
| Physical lines including blanks and comments | 5,129 | 5,959 |
| Python source bytes | 187,422 | 216,420 |
| Fixture build median over three runs | 3,186.608 ms | 3,370.794 ms |
| Tests passed / failed / skipped | 208 / 0 / 0 | 249 / 0 / 0 |
| Statements covered in `zarisql` | 1,039 / 1,152 (90.19%) | 1,209 / 1,314 (92.01%) |
| Branches covered in `zarisql` | 415 / 474 (87.55%) | 490 / 546 (89.74%) |

[The measurement runner](../tools/baseline.py) exports each Git revision
into a fresh directory. The pilot had no wheel build. Each timed run
therefore generates and validates all five CSV files and weaves the six
top-level PNGs. Wall time includes process startup and writes. Byte checks
run after the timer. The fixture builds matched their committed files in
all six runs. Both inventories contain the same weather and manufacturing
profiles for 2024 and 2025, 1,462 dates, 16 source nulls and 704 control
pairs. Timings are local observations. Coverage counts only the parent
pytest process, excluding child execution such as the isolated reader.

All 208 original tests remain unchanged. The 41 new cases include
[adapter comparisons](../tests/test_adapter_parity.py) on new 2025 weather
and 2024 factory panels and the saved W1 panel. Both paths agreed on the
fields, scales, states, values and traces. [Numeric checks](../tests/test_core.py)
exercise 1,024 small signed W1 inputs across both axes and every mask.
[Five JSON cases](../tests/vectors/inputs.json) matched their separately
stored expectations in forward and reverse order.

The [smoke examples](../tools/smoke.py) recovered 375 cents and
`(51, 50, 3, None)`. Two builds using the pilot commit timestamp produced
the same wheel bytes. The installed wheel recovered −4 in an environment
whose only distribution was `zarisql-core`. Fresh `-I -S` probes checked
the wheel and examples without site packages or project assets.

### Reproduce Phase 00

Use the [locked setup](../README.md#reproducible-setup) on Linux x86-64
with Python 3.12.14 and `libseccomp.so.2`. The traced runs also used
`strace`. The reports record the library versions. Run from the Phase 00
checkout with a writable scratch directory outside it. The two measurement
commands resolve to the full commits recorded above.

```sh
export TMPDIR=/workspace/scratch/phase00
export PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python -B -m tools.baseline 9a7423e106fe1a76761f6e07be016a2469015a05 > "$TMPDIR/baseline.json"
python -B -m tools.baseline 7290c3f3b22daa66f8c32816eba5f9a4168b665a > "$TMPDIR/phase-00-run.json"
python -B -S -m tools.smoke
python -m ruff check --no-cache .
python -m ruff format --no-cache --check .
git diff --check 9a7423e
export SOURCE_DATE_EPOCH=$(git show -s --format=%ct 9a7423e)
for run in dist1 dist2; do
  python -m pip wheel --no-index --no-deps --no-build-isolation --no-cache-dir -w "$TMPDIR/$run" .
done
cmp "$TMPDIR"/dist1/*.whl "$TMPDIR"/dist2/*.whl
mkdir -p "$TMPDIR/final"
git archive 7290c3f | tar -xf - -C "$TMPDIR/final"
cd "$TMPDIR/final"
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/final-tests.trace" python -B -m pytest -q -p no:cacheprovider -W error
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/final-replay.trace" python -B -m tools.day05 > "$TMPDIR/final-replay.json"
test "$(grep -vh sendfile "$TMPDIR"/final-*.trace | wc -l)" = 0
python - "$TMPDIR/final-replay.json" <<'PY'
import json
import sys
from pathlib import Path

def normalized(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    for calendar in report["measurements"]:
        for item in calendar["formats"]:
            del item["encode_ms"], item["decode_ms"]
    return json.dumps(report, sort_keys=True)

assert normalized("docs/day-05.json") == normalized(sys.argv[1])
PY
```

### Outcome and next step

**PASS.** The clean archive and coverage runs each passed 249 tests
with zero failures, errors or skips. Ruff lint, formatting and whitespace
checks passed. The final traces contained only local file copies, 4,952
for pytest and 8,405 for the replay. There were no socket calls, live
weather requests or paid services.

The [pilot replay](day-05.json) matched every field except elapsed
times. All 15 SQL answers held. Twelve blind calendars yielded 17,544
fields and 2,064 control pairs with zero mismatches. Both one-field edits
and all eight damaged images matched expectations. Each numeric trial
series recovered 5,848 fields with no silent errors. The four July panels
recovered all 496 lost fields. The four-hole basic witnesses still had
identical pixels and 16 unresolved fields, while W1 recovered both copies.

During development, two lint findings were fixed. An initial comparison
looked for timings on the calendar instead of each format. The corrected
comparison above passed. An early wheel test invoked pip, which probed
IPv6 loopback. Calling the locked build backend directly removed that
probe. The full traced rerun passed. Windows wheel hashes and dependencies
were checked on Linux. Native Windows execution remains unverified.

The next safe step is `Phase_01_Weather_and_Manufacturing.txt`.
Actual weather coverage and paired observations remain unverified.
No later phase, deployment or release was started.

## Phase 01 weather and manufacturing

**PASS · Both input collections.** Started `codex/phase-01-weather-and-manufacturing`
at `54abce874a1ed4fb7837f3ef62a9930563bffc98` on `main`, the merge of
[Phase 00](https://github.com/AaryaMody1301/ZariSQL/pull/6). The approved
[GO](FEASIBILITY.md) and [249-test baseline](phase-00-run.json) were present.
Implementation, data and tests are at `bbf3901359e8154b33a3f3ee12dda7d74a8b9f20`.
The remaining changes are documentation. At the Phase 01 tip, use
`git diff --stat 54abce8 HEAD`. No earlier test, pilot artifact or
`zarisql/` module changed.

### Evidence

- [Weather data by Open-Meteo.com](https://open-meteo.com/), NOAA NCEP
  and Copernicus C3S / ECMWF, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  [Credits and changes](../data/README.md) and the [input guide](INPUTS.md)
  cover licensing, sources, the date join and integer rounding. Weather
  retrieval is separate from the offline build. No paid access was used.
- The [snapshot](../data/snapshots/surat-2025.json.gz) contains 24 HTTP
  200 responses acquired 2026-12-28 between 11:42:39 and 11:44:37 UTC.
  The initial January checks were retained as the first two cache entries.
  The remaining 22 requests used the [downloader](../tools/fetch_weather.py).
  The [manifest](../data/phase01/manifest.json) records each request.
  The APIs accepted `gfs_global` and `era5` and supplied the requested
  series. They did not echo a model identifier. At the common request
  point 21.17° N, 72.83° E, the GFS and ERA5 grid points differed.
- [Coverage](../data/phase01/reports/coverage.json) shows 8,760 unique
  hourly timestamps per source, all 1,460 target measurements, 365 pairs
  per lead and 365 dates in common. No target or source value was missing.
  Against ERA5 reanalysis at 09:00 UTC, [annual MAE](../data/phase01/reports/weather_metrics.csv)
  was 2.0655, 2.0326 and 2.1899 °C at 24, 72 and 168 hours. The seven-day
  forecast was strictly closest on 113 dates. These results apply to this
  location, sample and reference. Station accuracy remains unmeasured.
- Both synthetic plants have the same [matched monthly totals](../data/phase01/reports/factory_metrics.csv).
  January gives 290/29,000 = 1% for each. A simple mean gives 1.2667%
  at A and 1% at B. February has zero inspections. March has 29 matched
  dates and two distinct unpaired dates. A full March or full-year rate
  is unknown. The [erasure check](../data/phase01/reports/erasure.json)
  recovered all 16 hidden fields across two dates at each plant, including
  an inspection null at each plant.
- All three 365-row [tables](../data/phase01/tables/) matched their CSV
  and Parquet copies. Replay from the monthly cache reproduced the snapshot
  exactly. Independent offline builds reproduced all 11 output files byte
  for byte. The explicit pilot fallback reported 363 synthetic pairs per
  lead and 361 common dates. Its reports are marked synthetic.

### Reproduction and validation

Use the [locked environment](../README.md#reproducible-setup) from Phase 00.
The measured host used Linux x86-64, Python 3.12.14, SQLite 3.53.1 and
PyArrow 27.0.0. The optional network command below is for refreshing
sources only. Use a fresh cache for new data. Do not expect the original
retrieval times or identical source responses on a refresh.

```sh
export TMPDIR=/workspace/scratch/phase01
python -B -m tools.fetch_weather --cache "$TMPDIR/cache" --snapshot data/snapshots/surat-2025.json.gz
```

For offline replay, use the checked-in snapshot. The following commands
also work with a different writable scratch directory. Run the archive
checks in a fresh directory. The pilot comparison omits only per-format
encode and decode timings.

```sh
export TMPDIR=/workspace/scratch/phase01
export PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python -m pip check
python -m ruff check --no-cache .
python -m ruff format --no-cache --check .
git diff --check 54abce8
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/pilot.trace" python -B -m tools.day05 > "$TMPDIR/pilot.json"
python - "$TMPDIR/pilot.json" <<'PY'
import json
from pathlib import Path
import sys

def normalized(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    for calendar in report["measurements"]:
        for item in calendar["formats"]:
            del item["encode_ms"], item["decode_ms"]
    return json.dumps(report, sort_keys=True)

assert normalized("docs/day-05.json") == normalized(sys.argv[1])
PY
mkdir -p "$TMPDIR/clean"
git archive bbf3901 | tar -xf - -C "$TMPDIR/clean"
cd "$TMPDIR/clean"
python -B -S -m tools.smoke
python -B -m zarisql validate
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/export.trace" python -B -m tools.phase01 --snapshot data/snapshots/surat-2025.json.gz --out "$TMPDIR/verified"
diff -qr data/phase01 "$TMPDIR/verified"
python -B -m tools.phase01 --synthetic --out "$TMPDIR/synthetic"
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/clean-tests.trace" python -B -m pytest -q -p no:cacheprovider -W error
test "$(grep -vh sendfile "$TMPDIR"/{pilot,export,clean-tests}.trace | wc -l)" = 0
```

The cache-only replay below was verified on the host with all 24
monthly entries already present. A missing entry triggers retrieval,
so keep this step outside the offline suite.

```sh
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/cache.trace" python -B -m tools.fetch_weather --cache "$TMPDIR/cache" --snapshot "$TMPDIR/replayed.json.gz"
cmp data/snapshots/surat-2025.json.gz "$TMPDIR/replayed.json.gz"
python -B -m tools.phase01 --snapshot "$TMPDIR/replayed.json.gz" --out "$TMPDIR/verified"
```

**310 passed, 0 failed, 0 skipped** in the clean archive. The 61
new tests exercise [hour alignment](../tests/test_surat.py),
[bounded requests with local doubles](../tests/test_fetch_weather.py),
[hand-calculated metrics](../tests/test_input_metrics.py) and
[independent export checks](../tests/test_phase01.py). The factory repair
also ran in a fresh interpreter with Python file opens blocked after
imports. The original replay matched every non-timing field in
[Day 5](day-05.json), including 12 blind calendars, the 31-versus-4
counterexample and all 15 SQL answers. Ruff, formatting, whitespace,
dependency and smoke checks passed.

There were zero network system calls for the cached snapshot and table
build. Test and pilot traces contained only local file copies, 4,952 and
8,405 respectively. No weather was requested by tests. During development
a coordinate assertion failed after grid metadata became numeric. It now
checks both full coordinate pairs and elevations against the responses.
The targeted and full reruns passed. Native Windows was not exercised.
Additional spend was ₹0.

The next safe step is `Phase_02_Visible_Format.txt`. The pilot images
remain synthetic. No new image format, deployment or release was made.

## Phase 00 recheck after GO

The owner selected Phase 00 again after the [core GO](FEASIBILITY.md).
The starting point on `main` was `849e8395e93c8a5b442d6d346f69d7086d81f318`.
It already contained [Phase 00](https://github.com/AaryaMody1301/ZariSQL/pull/6)
and [Phase 01](https://github.com/AaryaMody1301/ZariSQL/pull/7). This follow-up
keeps the [five pilot checkpoints](#historical-pilot-checkpoints),
[decision log](#decision-log), [v1 plan](#v1-plan) and
[frozen acceptance table](#frozen-v1-acceptance-table) in place.
The measured implementation on `codex/phase-00-core-revalidation` is
`8474b3144691afdb96d5830668b63eb99598d49a`. Compare it with
`git diff --stat 849e839 8474b31`. At the PR tip use `git diff --stat 849e839 HEAD`
to include documentation and measurements.

### What changed in recovery

- In the [three-erasure test](../tests/test_adapter_parity.py), the
  first round recovers June 11 and July 10 provisionally. In the next
  round, June 10 would have to be both 305 and 316 tenths of a degree.
  The solver already withheld the answers, but it dropped one supporting
  residual and replaced another with zero. It now retains all four
  residuals, including the earlier 338 and 324. The new [portable
  case](../tests/vectors/inputs.json) exercises this in both input orders.
  [Numeric regressions](../tests/test_core.py) cover W1 and a component
  whose totals disagree after an earlier repair.
- With column 10 intact, the donor border gives 3,760 across 12 values
  while the flowers give 3,749 across 12. The reader flagged this
  disagreement, but the adapter dropped it. The [report](FORMAT.md#reader-output)
  now preserves the checked pairs for comparison against intact cells
  only. Both paths report a residual of (11, 0) and withhold repairs
  in the disputed field. The [core guide](CORE.md) covers older reports.
  The PNG layout and checks are unchanged.
- Four initial trace checks and two adapter checks exposed these problems.
  After the adapter fix, an existing SQL test caught a lookup for an
  omitted border. The query now reports `INVALID` without citing that
  absent group. All 12 focused border and mismatch checks then passed.
  All 208 pilot tests and their original evidence files remain unchanged.

### Measured results

**PASS.** The [saved measurements](phase-00-recheck.json) record both
runs. The base ran in Cloud on Linux x86-64 with Python 3.12.14. After
a Cloud session limit interrupted the local follow-up, the
[GitHub Actions job](https://github.com/AaryaMody1301/ZariSQL/actions/runs/52465872296)
checked out `8474b31` on Ubuntu 24.04 with Python 3.12.3 and the same
locked packages. The [exact job commands](https://github.com/AaryaMody1301/ZariSQL/blob/2bf6f074fd537e66de6c7e46f9855410c1d4d635/.github/workflows/phase-00-recheck.yml)
remain in history. The temporary workflow was removed after the run.
The two machines and tracing conditions differ, so the build
times cannot establish a speed change.

| Measure | Base `849e839` | Recheck `8474b31` |
| --- | ---: | ---: |
| Python files across package, tools and tests | 61 | 61 |
| Physical lines | 7,324 | 7,526 |
| Source bytes | 266,386 | 274,983 |
| Median fixture build over three runs | 6,030.488 ms | 2,165.168 ms |
| Tests passed / failed / skipped | 310 / 0 / 0 | 318 / 0 / 0 |
| Parent-process statements in `zarisql` | 1,209 / 1,314 | 1,251 / 1,356 |
| Parent-process branches in `zarisql` | 490 / 546 | 512 / 568 |

Both builds reproduced all five pilot CSVs and six top-level PNGs.
The synthetic weather and manufacturing calendars still cover 1,462
dates across 2024 and 2025 with 16 source nulls and 704 control pairs.
The two smoke examples recovered 375 cents and `(51, 50, 3, None)`.
The [isolation tests](../tests/test_core_isolation.py) passed for both
the source and the dependency-free wheel. Dependency, lint and format
checks passed. The traces contained 4,952 `sendfile` entries for the
measurement run and 8,405 for the pilot, with no socket activity.

The replay matched [Day 5](day-05.json) except for the Python patch
version and elapsed times. All 15 SQL answers and all 12 format comparisons
held. The 12 blind calendars matched 17,544 fields and 2,064 control pairs.
Each numeric trial series recovered 5,848 fields with zero wrong repairs.
All 496 erased July fields were recovered. The four-hole panels still
had identical pixels. Both completions averaged 32 °C, but only one
reached 34 °C. The factory July rate remained 487 / 38,276.

### Reproduce the offline checks

Use the [locked Linux setup](../README.md#reproducible-setup), including
`libseccomp.so.2`. Wheel acquisition is a separate setup step. Run the
following from a checkout containing both revisions, with `strace` available.
The [baseline runner](../tools/baseline.py) builds three sets of fixtures
per revision, checks every output byte and runs the complete suite under
coverage with warnings treated as errors. The archive keeps the pilot
replay separate from the working tree.

```sh
export TMPDIR=/workspace/scratch/phase00-review
mkdir -p "$TMPDIR" "$TMPDIR/clean"
export PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INDEX=1
python -m pip check
python -B -m tools.baseline 849e839 > "$TMPDIR/base.json"
git archive 8474b31 | tar -xf - -C "$TMPDIR/clean"
python -B -S -m tools.smoke
python -B -m zarisql validate
python -m ruff check --no-cache .
python -m ruff format --no-cache --check .
git diff --check 849e839 HEAD
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/tests.trace" python -B -m tools.baseline 8474b31 > "$TMPDIR/review.json"
cd "$TMPDIR/clean"
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/pilot.trace" python -B -m tools.day05 > "$TMPDIR/pilot.json"
test "$(grep -vh sendfile "$TMPDIR"/{tests,pilot}.trace | wc -l)" = 0
python - "$TMPDIR/pilot.json" <<'PY'
import json, sys
from pathlib import Path

def normalized(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    print(report.pop("python"), report["replay"], len(report["answers"]))
    for calendar in report["measurements"]:
        for item in calendar["formats"]:
            del item["encode_ms"], item["decode_ms"]
    return json.dumps(report, sort_keys=True)

assert normalized("docs/day-05.json") == normalized(sys.argv[1])
PY
```

Native Windows execution remains unverified. No live retrieval ran.
The pilot uses synthetic weather. The separate [Phase 01 coverage
record](#phase-01-weather-and-manufacturing) is unchanged. Additional
spend was ₹0. The Phase 00 handoff is
`Phase_01_Weather_and_Manufacturing.txt`, already present through PR #7.
This follow-up stops at Phase 00.

## Phase 01 input recheck

Started from `567e850` on `main`, which includes [the original collections](https://github.com/AaryaMody1301/ZariSQL/pull/7)
and [the recovery recheck](https://github.com/AaryaMody1301/ZariSQL/pull/8).
The [input builder](../tools/phase01.py) used to reopen sources for their
checksums. Replacing a snapshot or recipe during a build could put the new
checksum beside tables made from the old bytes. The builder now hashes
the bytes it parsed. [Regression tests](../tests/test_phase01.py) replace
both files during a build and compare the entire manifest with the saved
one. They also cover corrupt or oversized weather data and ambiguous plant
recipes. The [adapter tests](../tests/test_surat.py) check the HTTP status
type before serialization.

Using the [locked Linux setup](../README.md#reproducible-setup) with
Python 3.12.14, the base passed 318 tests. A clean `git archive b44d239`
passed **329 tests with zero failures or skips**. The [focused offline
commands](INPUTS.md#offline-replay) passed 72 tests. Dependency, smoke,
Ruff lint and format checks passed. The full suite's network trace
contained only 4,952 local file copies. No live weather request ran in
that replay.

Both build modes matched their base outputs byte for byte. The checked
snapshot reproduced all 11 files under [data/phase01](../data/phase01/).
Reassembling its 24 cached responses with downloads disabled reproduced
the gzip bytes. A separate DuckDB check matched all three CSV and Parquet
pairs and the 78 weather and 26 plant metric rows. Coverage remains 365
common dates for Surat and 363 matched dates for each synthetic plant.
The full-year plant rejection rates remain unknown.

### Final Phase 01 verification

The [pilot GO](FEASIBILITY.md), [Day 5 evidence](day-05.json), [Phase 00
baseline](phase-00-run.json) and [recheck](phase-00-recheck.json) are
present. The changes from `567e850` to `f383849` cover Phase 01 inputs,
tests and documentation. Use `git diff --stat 567e850 f383849` for the
tested revision and `git diff --stat 567e850 HEAD` at the PR tip for the
final documentation as well. The core, image format, artwork, snapshot and
published tables are unchanged.

The original [plant demonstration](../tools/plants.py) isolated its test
replay but ran the build's recovery in the generator process. An initial
test saw zero worker calls. The build now starts the [worker](../tools/plant_worker.py)
with only the masked calendar and 43 controls. A test at the solver
boundary confirmed that opening the recipe raised `PermissionError`.
Both plants recovered eight withheld fields each, including a source null.
An additional offline trial injected a zero, a missing 72-hour forecast
and a missing ERA5 target hour on two dates. The CSV kept 365 dates,
with 364, 363 and 364 forecast pairs and 363 dates in common. The zero
remained numeric. Both gap reasons appeared in coverage.

#### Separate source check

The [Previous Runs](https://open-meteo.com/en/docs/previous-runs-api)
and [Historical Weather](https://open-meteo.com/en/docs/historical-weather-api)
documentation, [terms](https://open-meteo.com/en/terms),
[pricing](https://open-meteo.com/en/pricing) and [licence](https://open-meteo.com/en/licence)
were checked separately from the offline run. See [credits and changes](../data/README.md).
On 2026-12-29 at 07:32:07 UTC, two January requests to Open-Meteo returned
HTTP 200. The requested models were accepted. Neither response echoed
a model name. All 124 target measurements matched the January snapshot.
The results below concern ERA5 reanalysis and forecasts at different grids.

| Pinned identifier | Returned coordinates | Elevation | Hours | Non-null target values |
| --- | --- | ---: | ---: | ---: |
| `gfs_global` | 21.145462° N, 72.77344° E | 17 m | 744 | 93 / 93 |
| `era5` | 21.25° N, 72.75° E | 17 m | 744 | 31 / 31 |

To repeat just this **optional network check**, use the following from the
repository root. The snapshot stays unchanged. A later retrieval may differ.

```sh
python -B - <<'PY'
import gzip
from tools.fetch_weather import download
from tools.surat import parse, read_month, requests

with gzip.open("data/snapshots/surat-2025.json.gz") as source:
    saved = {item["meta"]["url"]: item for item in parse(source.read())}
for spec in requests()[:2]:
    targets, audit = read_month(spec, parse(download(spec)))
    original, _ = read_month(spec, saved[spec.url])
    print(audit, sum(v is not None for row in targets.values() for v in row),
          targets == original)
PY
```

#### Offline commands

Activate the [locked environment](../README.md#reproducible-setup) first.
Use a new scratch directory outside the checkout. The synthetic comparison
uses a second build from the base. All tests use bundled data or local
response doubles.

```sh
set -eu
export PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INDEX=1
TMPDIR="$(mktemp -d)"
export TMPDIR
mkdir "$TMPDIR/clean" "$TMPDIR/base"
git diff --check 567e850 HEAD
git archive 567e850 | tar -xf - -C "$TMPDIR/base"
git archive f383849 | tar -xf - -C "$TMPDIR/clean"
(cd "$TMPDIR/base" && python -B -m tools.phase01 --synthetic --out "$TMPDIR/base-synthetic")
cd "$TMPDIR/clean"
python -m pip check
python -B -S -m tools.smoke
python -B -m zarisql validate
python -m ruff check --no-cache .
python -m ruff format --no-cache --check .
for mode in archive synthetic; do
    if [ "$mode" = archive ]; then
        set -- --snapshot data/snapshots/surat-2025.json.gz
    else
        set -- --synthetic
    fi
    strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/$mode.trace" python -B -m tools.phase01 "$@" --out "$TMPDIR/$mode"
    python -B -m tools.phase01 "$@" --out "$TMPDIR/$mode"
done
diff -qr data/phase01 "$TMPDIR/archive"
diff -qr "$TMPDIR/base-synthetic" "$TMPDIR/synthetic"
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/focused.trace" python -B -m pytest -q -p no:cacheprovider -W error tests/test_surat.py tests/test_fetch_weather.py tests/test_input_metrics.py tests/test_phase01.py
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/suite.trace" python -B -m pytest -q -p no:cacheprovider -W error
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/pilot.trace" python -B -m tools.day05 > "$TMPDIR/pilot.json"
test "$(grep -vh sendfile "$TMPDIR"/*.trace | wc -l)" = 0
python - "$TMPDIR/pilot.json" <<'PY'
import json, sys
from pathlib import Path

def normalized(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    for calendar in report["measurements"]:
        for item in calendar["formats"]:
            del item["encode_ms"], item["decode_ms"]
    return report

assert normalized("docs/day-05.json") == normalized(sys.argv[1])
PY
```

#### Results and handoff

**PASS.** The clean Linux x86-64 archive on Python 3.12.14 passed 331 tests
with zero failures or skips, including 74 focused Phase 01 tests. The
dependency check, both smoke examples, CSV validation, Ruff lint and
format checks, and whitespace checks passed. Both offline commands
verified their own output on rerun. All 11 archived-weather outputs and
the synthetic build matched their respective baselines byte for byte.
The focused tests and both builds had empty network traces. The full
suite and pilot recorded only 4,952 and 8,405 local file copies respectively.

The [Day 5 replay](day-05.json) matched every field except elapsed times.
All 15 SQL answers held. Twelve blind calendars matched 17,544 fields
and 2,064 control pairs. All 496 July fields recovered. The two basic
four-hole panels remained identical with opposite threshold answers,
so the threshold stayed unknown.

No Phase 01 blocker remains. Native Windows was not exercised. The
separate January source check did not refresh the tracked archive.
Station accuracy and exact issuance times remain unverified. Additional
spend was ₹0. The next prompt is `Phase_02_Visible_Format.txt`.

## Phase 02 visible format

**PASS.** Base `33e0deb` on `main` contains the [pilot GO](FEASIBILITY.md),
[Day 5 evidence](day-05.json), grid engine and verified Phase 01 inputs.
Implementation `2b117b9` adds layout 2. The follow-up changes only the
README, data credits, input guide, format specification and this record.
All 11 Phase 01 files matched an offline build from the bundled snapshot.

### Changes and evidence

- [Packet writer](../zarisql/stitches.py), [contract](../zarisql/contract.py),
  [weaver](../zarisql/weave.py) and [legend](../zarisql/legend.py) preserve
  the pilot's calendar and anchors. Layout 2 adds the compass, series,
  target and source codes, readable axes, attribution and border guide.
  The schema ID fixes field order and units. Basic protection reserves a
  separate rail for future reinforced controls.
- [Reader](../zarisql/decode.py) and [pixel sampler](../zarisql/pixels.py)
  enforce the geometry, contrast, header dictionary, per-block checks and
  field limits. The [adapter](../zarisql/repair.py) validates layout 2
  evidence. The [pilot W1 reader](../zarisql/weighted.py) accepts only
  layout 1. The numerical solver and all pilot fixtures are unchanged.
- The [builder](../tools/phase02.py) produces three full panels, the enlarged
  [motif locator](../artwork/phase02/locator.png) and a
  [comparison report](../artwork/phase02/verification.json). The
  [37 tests](../tests/test_visible_format.py) include small synthetic
  [reference strips and expected tables](../tests/vectors/visible/).
  No fixture or source file enters the reader.

| Original 2025 PNG | File bytes | Dates | Fields | Source nulls | Control pairs | Mismatches original / from RGB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Surat](../artwork/phase02/surat-2025.png) | 1,552,767 | 365 | 1,460 | 0 | 172 | 0 / 0 |
| [Synthetic plant A](../artwork/phase02/plant-a-2025.png) | 1,417,273 | 365 | 1,460 | 4 | 172 | 0 / 0 |
| [Synthetic plant B](../artwork/phase02/plant-b-2025.png) | 1,417,888 | 365 | 1,460 | 4 | 172 | 0 / 0 |

The builder compares dates, typed values, null masks, identity and every
sum and count. The [plain-grid comparison](../tools/day03.py) groups the
source rows directly by month and day, independently of the border writer
and solver. Each original has **17,520 core bits**, 372 markers, 8 compass
bits, 152 header bits, 6,364 redundant control bits, 172 alignment bits
and 6,544 local check bits. That gives 31,132 sampled stitches. See the
[bit budget](FORMAT.md#cell-states-and-bit-budget) for leap years.

Four additional calendars generated at test time used years 2040, 2041,
2042 and 2044 with seeds `7261 + year`. After covering the pallu and top
labels, reversing the colors and saving from raw RGB, the isolated Linux
reader matched 1,462 dates, 5,848 fields including 466 nulls, and 688
control pairs. Boundary tests verified the factory monthly pair (126914, 31)
and negative weather sums. The reader rejected wrong markers, bad headers,
unrecognized IDs and rotations. Checked but forbidden values and blocks
copied between plants failed locally.

In the layout 2 synthetic weather test, all 124 erased July fields were
recovered. With the four other tiles erased instead, both completions
gave identical RGB pixels across the entire panel and all 16 lost fields
remained unresolved. The separate legacy Day 5 replay matched every saved
result except elapsed times, including all 15 SQL answers.

### Offline reproduction

Use the [locked Linux setup](../README.md#reproducible-setup) with
`strace` and `libseccomp.so.2`. Commands below replay the checks from a
clean archive. The two builder runs share an output path to verify
reproducibility. The acquisition command is separate and was never run.

```sh
set -euo pipefail
export PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INDEX=1
TMPDIR="$(mktemp -d)"
export TMPDIR
offline_check() {
    local trace_path="$TMPDIR/$1.trace"
    shift
    strace -f -qq -yy -e trace=network -e signal=none -o "$trace_path" "$@"
}
git diff --check 33e0deb HEAD
mkdir "$TMPDIR/clean"
git archive 2b117b9 | tar -xf - -C "$TMPDIR/clean"
cd "$TMPDIR/clean"
python -m pip check
python -B -S -m tools.smoke
python -B -m zarisql validate
python -m ruff check --no-cache .
python -m ruff format --no-cache --check .
offline_check inputs python -B -m tools.phase01 --snapshot data/snapshots/surat-2025.json.gz --out "$TMPDIR/inputs"
diff -qr data/phase01 "$TMPDIR/inputs"
offline_check build python -B -m tools.phase02 --out "$TMPDIR/examples" > "$TMPDIR/summary.json"
offline_check repeat python -B -m tools.phase02 --out "$TMPDIR/examples" > "$TMPDIR/repeat.json"
diff -qr artwork/phase02 "$TMPDIR/examples"
cmp "$TMPDIR/summary.json" "$TMPDIR/examples/verification.json"
cmp "$TMPDIR/summary.json" "$TMPDIR/repeat.json"
for series in surat plant-a plant-b; do
    offline_check "$series" python -B -m zarisql.decode "$TMPDIR/examples/$series-2025.png" > "$TMPDIR/$series.json"
done
offline_check visible python -B -m pytest -q -p no:cacheprovider -W error tests/test_visible_format.py
offline_check suite python -B -m pytest -q -p no:cacheprovider -W error
offline_check replay python -B -m tools.day05 > "$TMPDIR/replay.json"
if grep -hv 'sendfile(' "$TMPDIR"/*.trace; then exit 1; fi
python -B - "$TMPDIR/replay.json" <<'PY'
import json, sys
from pathlib import Path

def normalized(path):
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    for calendar in report["measurements"]:
        for item in calendar["formats"]:
            del item["encode_ms"], item["decode_ms"]
    return report

assert normalized("docs/day-05.json") == normalized(sys.argv[1])
PY
```

### Result and handoff

On Linux x86-64 with Python 3.12.14 and Pillow 13.0.0, **368 passed,
0 failed, 0 skipped** in 226.26 s. The 37 focused cases passed in
45.53 s. Dependency, smoke, CSV validation, formatting, lint and diff
checks passed after correcting initial lint findings. All three CLI
reads returned `ok`. All five Phase 02 files matched byte for byte.
Build and CLI network traces were empty. The focused tests, full suite
and pilot replay recorded only local file copies via `sendfile`
(1,084, 6,038 and 8,405 respectively).

Additional spend was ₹0. No open Phase 02 gaps remain. Native Windows
was untested. Only upright, unscaled digital originals are supported.
CRC checks cannot authenticate a source. The browser decoder and
reinforced mode are future work. Next prompt is `Phase_03_Browser_Decoder.txt`.

## Phase 03 browser decoder

The starting revision was `514dd43` on `main`. The [pilot GO](FEASIBILITY.md),
[recorded replay](day-05.json) and [Phase 02 evidence](#phase-02-visible-format)
were present. The five Phase 02 outputs reproduced from the bundled
tables and all 37 visible format tests passed. The base had no browser app.

### Changes

- `eb09590` added the [Vite project](../web/), local fonts, TypeScript
  [PNG reader](../web/src/png.ts), [geometry](../web/src/geometry.ts),
  [decoder](../web/src/reader.ts), [worker](../web/src/worker.ts),
  [grid adapter](../web/src/table.ts), upload, inspector, sortable
  table and verified exports. Only the two optional sample buttons
  load sample PNGs. The reader entry point contains no sample inputs.
- `ccf595c` completed the [browser harness](../web/test/cross.mjs),
  native-pixel comparison and rejection tests. The [Python helper](../tools/phase03.py)
  and [portable vectors](../tests/vectors/visible/reader.json) live
  outside the browser build. The solver, reference reader, panel
  format and original fixtures are unchanged.
- The documentation follow-up adds the [user guide](BROWSER.md),
  [Plant B screenshot](phase-03-reader.png), run report, README and
  this record. No deployment or remote data acquisition was performed.

### Reproduction

The reference environment used Linux x86-64, Python 3.12.14, Pillow
13.0.0, Node 24.22.3, npm 11.19.1 and Chromium 156.0.8078.79.
Vite 8.4.6, TypeScript 5.9.3 and Playwright Core 1.66.1 are pinned
in the [lockfile](../web/package-lock.json). Prepare the [Python environment](../README.md#reproducible-setup)
and cache the locked dependencies with `npm ci --ignore-scripts --no-audit --no-fund`
in `web/` once. Browser tests use installed Chromium and bundled fonts.
Run from the repository root with the virtual environment active.

```sh
set -euo pipefail
export PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
TMPDIR="$(mktemp -d)"
export TMPDIR
trace_run() {
    local path="$TMPDIR/$1.trace"
    shift
    strace -f -qq -yy -e trace=network -e signal=none -o "$path" "$@"
}
git diff --check 514dd43 HEAD
mkdir "$TMPDIR/base" "$TMPDIR/clean" "$TMPDIR/final"
git archive 514dd43 | tar -xf - -C "$TMPDIR/base"
git archive eb09590 | tar -xf - -C "$TMPDIR/clean"
git archive ccf595c | tar -xf - -C "$TMPDIR/final"
cd "$TMPDIR/base"
trace_run phase02 python -B -m tools.phase02 --out "$TMPDIR/rebuild"
diff -qr artwork/phase02 "$TMPDIR/rebuild"
trace_run base python -B -m pytest -q -p no:cacheprovider -W error tests/test_visible_format.py
cd "$TMPDIR/clean"
trace_run suite python -B -m pytest -q -p no:cacheprovider -W error
trace_run replay python -B -m tools.day05 > "$TMPDIR/replay.json"
python -B - "$TMPDIR/replay.json" <<'PY'
import json, sys
from pathlib import Path

def normalized(path):
    d = json.loads(Path(path).read_text())
    for group in d["measurements"]:
        for item in group["formats"]:
            del item["encode_ms"], item["decode_ms"]
    return d

assert normalized(sys.argv[1]) == normalized("docs/day-05.json")
PY
cd "$TMPDIR/final"
python -m pip check
python -B -S -m tools.smoke
python -B -m zarisql validate
python -m ruff check --no-cache .
python -m ruff format --no-cache --check .
trace_run final-suite python -B -m pytest -q -p no:cacheprovider -W error
if grep -hv 'sendfile(' "$TMPDIR"/*.trace; then exit 1; fi
cd web
npm ci --offline --ignore-scripts --no-fund --no-audit
SEED=731003 npm --offline run cross > "$TMPDIR/final-cross.log" 2>&1
sed -n '/^{$/,$p' "$TMPDIR/final-cross.log" > "$TMPDIR/report.json"
SEED=946391 node test/cross.mjs > "$TMPDIR/second-cross.log" 2>&1
```

### What the browser checks established

The [saved run](phase-03.json) used six fresh Chromium contexts at
`/ZariSQL/`. Playwright intercepted the static assets, then disabled
networking. The harness opened RGB-only PNGs with misleading randomized
filenames. It compared each PNG with both bundled sample files to verify
that none was bundled. Expected tables stayed in the parent process.
Only after the context closed did the runner compare the downloads
with Python, including the complete evidence and all four typed grids.

| Seed 731003 case | Calendar dates | Verified fields | Source nulls | Usable control pairs | Issues |
| --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic weather 2072 | 366 | 1,464 | 101 | 172 | 0 |
| Synthetic factory values with custom origin 2099 | 365 | 1,460 | 126 | 172 | 0 |
| Layout 1 synthetic weather 2100 | 365 | 1,460 | 121 | 172 | 0 |
| Factory vectors 2031 | 365 | 1,460 | 4 | 172 | 0 |
| Weather vectors 2032 | 366 | 1,464 | 4 | 172 | 0 |
| Damaged synthetic factory 2067 | 365 | 1,444 | 109 | 156 | 8 |
| **Total** | **2,192** | **8,752** | **465** | **1,016** | **8** |

There were zero mismatches in the six JSON and CSV comparisons.
All 393,216 bytes across six native January 1 crops matched Pillow.
The weather vector reached −31,000 and the factory vector reached
126,914 at count 31. Four damaged dates were withheld. A whole-tile
erasure, broken stitch, failed check and forbidden downtime remained
distinct. Four separate borders had a capacity error, disagreement,
bad symbol or failed check. No repair was attempted.

The interactive checks covered keyboard selection, drag and drop,
sorting, 4× zoom, cancellation, overlapping reads, file replacement,
clearing, CSV and JSON downloads and 12 rejected inputs. Local files
triggered zero requests after startup. The two sample buttons each
requested exactly one intercepted PNG. A separate loopback Vite preview
served the HTML, JavaScript and CSS at `/ZariSQL/`. Desktop and narrow
Chromium layouts were inspected. No physical mobile device was tested.

Seed `946391` repeated all six comparisons and interaction checks.
It produced 466 checked source nulls and again matched every field,
grid, control, tile and export. The four non-vector calendars draw
independent seeds in each run. All test calendars are synthetic,
including the one labelled custom to exercise that origin code.

### Corrections and handoff

An early replacement test found that a fatal marker error printed the
rejected calendar's year after resetting the display. It was derived
from the incoming header. The reader now gives the month and day of
the fault, and the unchanged stale-state assertion passed on rerun.
Initial Ruff findings in the new Python helper were corrected.

The 12 Node tests passed with no failures or skips. They covered
PNG bounds, checksums, truncation, extra bytes, decompression limits,
Adam7 passes, Gregorian leap rules, both old four-hole witnesses,
out-of-range codes with valid checks and exact CSV reproduction for
all three Phase 01 tables. The [Day 5 replay](day-05.json) matched
every recorded result apart from elapsed times. All 15 SQL answers
held and the two four-hole completions stayed indistinguishable.

**PASS.** Both clean archive runs passed 368 Python tests with zero
failures or skips (179.49 s at `eb09590`, 189.20 s at `ccf595c`).
Dependency, smoke, CSV validation, type, production build, Ruff,
formatting and diff checks passed. The traced Python commands showed
only local `sendfile` copies, with 6,038 for each full suite, 1,084
for the focused baseline and 8,405 for the replay. The Phase 02 build
trace was empty. Browser request checks were separate from syscall tracing.

No Phase 03 blocker remains. Firefox, Safari, native Windows and physical
devices were untested. The browser reads basic panels only and leaves
lost values unresolved. Additional spend was ₹0. Next prompt is
`Phase_04_Recovery_Lab.txt`.

## Phase 04 recovery lab

Base `5d60ca57faa8647960d8ab16d920c5259422aa91` on `main` (PR #11).
The [feasibility GO](FEASIBILITY.md), [pilot recovery](#day-4-recovery),
[Phase 03 run](phase-03.json) and independent browser reader were present.
The initial Phase 03 replay passed 12 Node tests and six fresh comparisons
with seed 731003. Existing Python peeling, W1 pair arithmetic, damaged-cell
handling and factory validation were retained. The first focused Python
run during integration passed 95 tests.

### Changes from the base

- `zarisql/core/solver.py` checks attainable weighted validity for sparse
  calendar positions. `stitches.py`, `legend.py`, `weave.py`, `decode.py`
  and `repair.py` add layout 2 W1 encoding, reading and surviving-control
  validation. Protection defaults to basic. The pilot reader remains separate.
- `web/src/solve.ts` implements the [portable contract](CORE.md) with no
  runtime imports. The browser reader, worker, table, session controller
  and views now support [pixel damage and recovery](RECOVERY.md#layout-2-recovery-lab).
  The [two synthetic originals](../web/public/lab/) are separate from
  the worker and loaded only on request. No SQL or acquisition changes.
- [Python checks](../tests/test_phase04.py), [comparison generator](../tools/phase04.py),
  [numeric tests](../web/test/recovery.test.mjs) and [browser checks](../web/test/lab.mjs)
  accompany the format, core, browser, recovery and README updates.

### Reproduce offline

Run from the repository root with the pinned Python and npm dependencies
already available locally. This run used Python 3.12.14, Pillow 13.0.0,
Node 24.22.3 and system Chromium 156.0.8078.79 on Linux. Use a fresh
temporary directory outside the served tree. The lab comparison consumes
only generated test PNGs through the file chooser. Its parent process
reads the separate expected findings after closing each local-file context.

```sh
. .venv/bin/activate
export TMPDIR="$(mktemp -d)" PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python -m pip check
python -B -S -m tools.smoke
ruff check .
ruff format --check .
python -B -m pytest -q -p no:cacheprovider -W error tests/test_{core,visible_format,adapter_parity,reinforced}.py
python -B -m pytest -q -p no:cacheprovider -W error tests/test_phase04.py
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/suite.trace" python -B -m pytest -q -p no:cacheprovider -W error
python -B -m tools.phase04 --out "$TMPDIR/extended" > "$TMPDIR/extended.json"
cmp docs/phase-04.json "$TMPDIR/extended.json"
cd web
npm ci --offline --no-fund --no-audit --ignore-scripts
SEED=731003 npm --offline run cross
npm --offline run build
node test/lab.mjs "$TMPDIR/extended"
cd ..
git diff --check
```

### Findings and limits

- The full Python suite passed 374 tests in 196.35 s. The network trace
  contained only 6,038 local `sendfile` operations. Dependency, standard
  library smoke, Ruff, formatting, type and production build checks passed.
- All 16 Node tests passed. They include the six portable cases in both
  orders, an independent oracle over 1,848 small weighted inputs, 1,462
  individual dates and 48 months across both synthetic profiles in 2024
  and 2025. The Phase 03 browser comparison again matched six full reports
  and CSVs and rejected 12 invalid inputs.
- [Fourteen cases](phase-04.json) matched independently masked numerical
  grids, isolated Python reads and Chromium findings including traces.
  The parent checked 472 recovered fields including six nulls against
  withheld truth. It found zero wrong recoveries. Another 96 fields
  remained unresolved. The synthetic factory reached `[2030624,496]`.
- Erasing all July tiles returned 124 fields in either mode. The two
  basic four-hole images had identical full RGB bytes. Both leave 16
  fields unresolved and give opposite answers about reaching 34 °C.
  Reinforced controls determined all 16 for each witness. Losing both
  affected W1 borders stalled recovery again. Removing the June and day
  10 borders leaves June 10 free to change the previously exact June sum.
- Both exported four-hole copies matched the independent damaged pixels
  and reproduced all findings in fresh contexts. Keyboard checks covered
  editing, reset, replay, a changed reading, border loss and seed 731004.
  Local-file contexts made no requests after startup. Each sample context
  requested only its selected PNG and was then taken offline.

No failed or skipped automated tests remain. Initial Ruff findings on
new imports and dictionary syntax were corrected. Firefox, Safari,
physical touch devices and other operating systems were untested. The
solver can stall without proving ambiguity. A broken container or header
can prevent reading the panel. Spend was ₹0. No weather fetch or deployment.
The next prompt is `Phase_05_Evidence_Aware_SQL.txt`.

## Phase 05 evidence-aware SQL

Base `255d4b622056b81dfb9c7977fbdc534d90799752` on `main` (PR #12).
The [GO and counterexamples](FEASIBILITY.md), [Day 5 SQL pilot](day-05.json)
and [Phase 04 recovery evidence](phase-04.json) were present. The focused
baseline passed 28 tests in 24.69 s. The Python query implementation stays
independent of the browser and the portable recovery engine is unchanged.

### Changes from the base

- [Browser SQL](../web/src/sql/) builds in-memory views from this image's
  checked observations, field findings and surviving controls. The
  [templates](../web/src/sql/templates.ts) and [checks](../web/src/sql/proof.ts)
  separate whole-group proofs from queries on available dates. Results
  link to pixel coordinates and export evidence as JSON.
- The web entry point, inspector, recovery lab, style sheet, HTML, npm
  lock and Vite build integrate the worker, limits and licence notices.
  [README](../README.md), [browser](BROWSER.md), [core](CORE.md) and
  [SQL guide](SQL.md) cover how to use and interpret it.
- [Synthetic fixtures](../tools/phase05.py), [numeric tests](../web/test/sql.test.mjs)
  and [browser comparisons](../web/test/sql.mjs) accompany the change.
  The [browser harness](../web/test/browser.mjs) permits local SQL assets
  only in the SQL run. It rejects unexpected requests.

### Reproduce offline

Use Linux, a local Chromium executable, the [locked Python environment](../README.md#reproducible-setup)
and an npm cache populated for this platform. This run used Python 3.12.14,
Pillow 13.0.0, Node 24.22.3, npm 11.19.1, TypeScript 5.9.3, Vite 8.4.6 and
Chromium 156.0.8078.79 on x86-64. The initial dependency install added
`@duckdb/duckdb-wasm@1.32.0` and the development types
`@types/emscripten@1.40.1`. All comparisons below run offline. The SQL
runner generates its own disposable PNGs. Its parent reads the expected
answers and source CSVs only after closing the browser contexts.

```sh
. .venv/bin/activate
export TMPDIR="$(mktemp -d)" PYTHONHASHSEED=0 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
python -B -m pip check
python -B -S -m tools.smoke
ruff check .
ruff format --check .
python -B -m pytest -q -p no:cacheprovider -W error tests/test_{queries,rectangle,day05,phase04}.py
strace -f -qq -yy -e trace=network -e signal=none -o "$TMPDIR/suite.trace" python -B -m pytest -q -p no:cacheprovider -W error
awk -F'[( ]+' '{print $2}' "$TMPDIR/suite.trace" | sort | uniq -c
python -B - <<'PY'
import json
from pathlib import Path
from tools.day05 import examples, compare_factory
engine, answers, masked = examples()
factory = compare_factory(answers, masked)
saved = json.loads(Path("docs/day-05.json").read_text())
assert json.loads(json.dumps(answers)) == saved["answers"]
assert json.loads(json.dumps(factory)) == saved["withheld_factory"]
print(engine, len(answers), "pilot answers and factory comparison matched")
PY
python -B -m tools.phase04 --out "$TMPDIR/phase04" > "$TMPDIR/phase04.json"
cmp docs/phase-04.json "$TMPDIR/phase04.json"
cd web
npm ci --offline --ignore-scripts --no-audit --no-fund
npm --offline run build
npm --offline test
node test/sql.mjs "$TMPDIR/run.json"
node --test test/sql.test.mjs
SEED=731003 npm --offline run cross
cmp node_modules/@duckdb/duckdb-wasm/dist/duckdb-eh.wasm dist/assets/duckdb-eh-*.wasm
cmp node_modules/@duckdb/duckdb-wasm/dist/duckdb-browser-eh.worker.js dist/assets/duckdb-browser-eh.worker-*.js
node test/lab.mjs "$TMPDIR/phase04"
node test/sql.mjs "$TMPDIR/recheck-run.json"
cmp "$TMPDIR/run.json" "$TMPDIR/recheck-run.json"
cd ..
cmp docs/phase-05.json "$TMPDIR/recheck-run.json"
git diff --check
```

### Results and interpretation

- All 374 Python tests passed in 182.09 s. The trace showed 6,038 local
  `sendfile` calls only. Dependency, standard-library smoke, Ruff, format,
  type and production build checks passed. All 19 Node tests passed,
  including a four-loop oracle for 625 small rectangles and a factory
  case with individually feasible but jointly impossible margins.
- The original Python pilot with DuckDB 2.0.1 reproduced all 15 saved
  answers and its withheld factory comparison. The Phase 03 browser
  comparison matched six reports and CSVs, including 393,216 native
  tile bytes, and rejected 12 invalid inputs. The Phase 04 report was
  byte-identical with 472 recovered fields, six recovered nulls and
  zero silent errors. Chromium matched all 14 sets of findings and
  traces plus two fresh imports of damaged copies.
- DuckDB-Wasm reported DuckDB **v1.4.3**. The built worker (772,759 bytes)
  and Wasm (34,242,586 bytes) matched the installed EH files byte for byte.
  Each of two new offline Chromium contexts loaded exactly these two assets
  after startup, with zero unexpected requests. The suite exercised
  cancellation, replacement, reset, a narrow viewport, offline re-import
  of a W1 copy and unlinked custom results. It exported 74 answers and
  rejected 16 disallowed or oversized queries.
- In [the report](phase-05.json), each `pilot` entry lists status, result,
  numerator and denominator. Weather numerators use tenths of °C and
  factory rates display percentages. All 15 answers agreed with Day 5,
  including the 30.2 °C direct reading, January 9 source null, 32.4 °C
  July 10 recovery and a contradiction between 324 and 335 tenths.
- Two disjoint residual sums give 1,280 tenths over four readings.
  Each cell's tight range is −36 to 100 °C. Of 2,001 possible first
  values, 1,361 satisfy both margins. 1,322 completions reach 34 °C
  and 39 do not. The examples remain separate from all tables.
- The 365 common Surat dates reproduced the five largest misses, all
  36 monthly lead metrics, three hot runs and 166 strict seven-day wins.
  Separate synthetic cases checked deterministic ties, gaps, source
  nulls and a month with no common dates.
- All 24 plant-month comparisons matched independent paired totals.
  January gave 290 / 29,000 for both plants. Only A triggered the daily
  review above 5%. Averaging A's daily percentages would give 1.2667%.
  February had zero inspections. March had 30 known counts per field
  but only 29 matched dates, giving 344 / 34,400. The pilot's erased
  July retained a proven 487 / 38,276 monthly ratio while the daily
  ratio stayed unknown. Lost overlap evidence also gave UNKNOWN.

### Corrections and limits

The initial build needed pinned Emscripten type declarations and explicit
decimal handling. A worker setup probe exposed the difference between a
Request and its URL. The worker now checks the URL before loading its one
Wasm blob. An early browser test tried to choose a field while the rate
question hid it. The test now selects the reading question first.

The unchanged Phase 03 pixel comparison caught the lab selecting July
on first import of a synthetic weather panel. A fresh file again opens
the inspector on January 1. The two built-in lab samples keep their
July 10 selection, which the lab test now checks. A new W1 test also
caught a contradiction pointing to a missing month control. It now
links to the surviving weighted packet and still withholds the answer.

No automated checks failed or were skipped on the final runs.
Custom SQL is restricted to complete or fully recovered panels and a
limited SELECT grammar. Arbitrary projections stay unlinked. The limits
[documented here](SQL.md#editable-sql-and-operational-limits) provide no
general sandbox guarantee. Disconnected cold starts require a locally
served installation and WebAssembly exception handling. Firefox, Safari,
physical mobile devices and other operating systems were untested.
Spend was ₹0. No weather retrieval, external query service or deployment.
The next prompt is `Phase_06_Offline_Exhibition.txt`.
