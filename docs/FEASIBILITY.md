# Day 5 · Which answers survive missing data?

**PASS · GO for the core, subject to owner review.** The same recovery
code handled synthetic weather and factory records. SQL could certify a
mean and a monthly reject rate while leaving individual values unknown.
That distinction is worth preserving. For ordinary storage and retrieval,
CSV and Parquet were much smaller and faster.

| Decision flag | Evidence |
| --- | --- |
| Core | **GO.** Both calendars, blind reads, repair, ambiguity, SQL and paired measurements passed the pilot checks. |
| Weather source | **Synthetic only.** The [Day 1 availability check](STATUS.md#separate-open-meteo-availability-check) was separate. No live lookup ran on Day 5. No real forecast or accuracy claim follows. |
| Parquet | **Measured.** PyArrow 27.0.0 round-tripped all four calendars. |
| Design | **Inspected by Codex.** No human review or approval is recorded. |

## Reproduce the evidence

Use Linux with `libseccomp.so.2` and Python 3.12 or newer. From the
repository root, install the [dependencies once](../README.md#run-offline).
Then run the entire experiment offline with one command.

```sh
python -B -m tools.day05
```

The command writes JSON to standard output and uses temporary directories
for the image trials. Compare the [saved report](day-05.json) apart from
machine-dependent timings. For a short walkthrough use
`python -B -m tools.day05 --demo`. Run `python -B -m pytest -q` for the tests.
The [session log](STATUS.md#day-5-sql-and-decision) gives the revision,
exact checks, regressions found and reruns.

### What enters a query

The [runner](../tools/day05.py) passes each image separately through the
[isolated pixel reader](STATUS.md#isolation-and-limits). The [Day 4 adapter](../zarisql/repair.py)
consumes its checked rows, evidence states and surviving controls. The
[SQL templates](../zarisql/queries.py) use a fresh in-memory DuckDB database
per report, with SQLite as a fallback. There is no join across panels.
Each real date has four field entries even after damage. No original CSV,
answer key, candidate completion or weighted control enters the query.

Each answer includes the template, result, unit, status, coverage,
denominator, assumptions and evidence references. Look up the image or
damage recipe first, then the dates and one-based control groups in the
[reader report](FORMAT.md#reader-output). Sums, counts and comparisons use
integers. Division uses exact fractions until decimal display.

| Status | What the report establishes |
| --- | --- |
| `VERIFIED` | A direct reading, a checked source null or an aggregate certified by surviving evidence. |
| `RECOVERED` | The answer needs a unique inference, which may establish nullness. |
| `BOUNDED` | The stated assumptions give a tight interval with both endpoints attainable. |
| `UNKNOWN` | Evidence cannot choose a result, or the requested rate is undefined. The reason distinguishes these cases. |
| `INVALID` | The checked evidence contradicts itself. The query withholds the result. |
| `UNSUPPORTED` | The question falls outside the implemented templates, for example a shift breakdown. |

An explicit `source_null` records a known absence. A numeric zero contributes
to the count. An unresolved field has no numeric SQL value and retains its
state. The aggregate templates count these addresses before accepting a
result. A detected contradiction blocks numeric answers for that panel. A missing control supplies no zero and a broken check supplies no
measurement.

## Synthetic Surat · 24-hour forecast at 09:00 UTC

On the [panel with all July flowers erased](../artwork/day04/surat-2025-july.png),
January 1 reads **30.2 °C** and January 9 reads **source null**, both
`VERIFIED`. Column 10 has 3,749 tenths across 12 readings. Eleven surviving
readings contribute 3,425. The only missing contribution is 324 tenths,
so **July 10 is 32.4 °C**, `RECOVERED`.

For the contradiction test, erase only July 10 in the [intact panel](../artwork/surat-2025.png).
Replace the day-10 medallion with the checked one from the [four-hole panel](../artwork/day04/four-a.png).
July implies 324 tenths. Column 10 now implies 335. The result is
`INVALID`, with both deductions in the report.

### Four erased dates

This is a separate decode of the basic four-hole panel. The dates, in
order, are June 10, June 11, July 10 and July 11 of 2025. The first
forecast field uses **integer tenths of °C**. No weighted controls apply.
The SQL subtracts the sum and count of direct numeric readings from each
gold pair.

| Group | Border (sum, count) | Visible (sum, count) | Remaining (sum, count) |
| --- | ---: | ---: | ---: |
| June | 9,824 · 30 | 9,184 · 28 | 640 · 2 |
| July | 9,300 · 31 | 8,660 · 29 | 640 · 2 |
| Column 10 | 3,760 · 12 | 3,120 · 10 | 640 · 2 |
| Column 11 | 3,843 · 12 | 3,203 · 10 | 640 · 2 |

Each group has two holes and two outstanding numeric contributions. No
hole in this field can be null. Add the two disjoint months once. The
columns constrain those same cells. The four-hole mean is **1,280 ÷ 4 ÷
10 = 32 °C**, `VERIFIED`.

Let `x` be June 10 in tenths. The first row fixes June 11 at `640 − x`,
the first column fixes July 10 at `640 − x`, and the second row fixes
July 11 at `x`. The second column also sums to 640. Each cell must lie in
[−1000, 1000]. Intersecting that domain with `−1000 ≤ 640 − x ≤ 1000`
leaves **−360 ≤ x ≤ 1000**, or **−36.0 to 100.0 °C**, `BOUNDED`.
This wide interval reflects the [encoding domain](FORMAT.md#surat-weather).
There is no climate prior or cross-field weather rule.

The [independent enumeration](../zarisql/rectangle.py) tried all 2,001
values of the free integer and checked each against the derived interval.
Exactly 1,361 worked, including both endpoints. Of those, 1,322 reach
34 °C somewhere and 39 do not. These counts describe possibilities,
without assigning probabilities. The answer to **did any reach 34 °C?**
is `UNKNOWN`.

| Possible values in °C | June 10 | June 11 | July 10 | July 11 | Any ≥ 34 °C? |
| --- | ---: | ---: | ---: | ---: | --- |
| Witness A | 30 | 34 | 34 | 30 | Yes |
| Witness B | 32 | 32 | 32 | 32 | No |

The witnesses illustrate the disagreement. They stay outside the SQL
facts. The [Day 4 proof](RECOVERY.md#why-the-four-missing-forecasts-have-a-known-mean)
checks all fields and shows that both completions leave identical pixels.

## Synthetic factory · reject rate

Compute `SUM(units_rejected) / SUM(units_inspected)` on **one set of dates**
where both counts are numeric. The SQL uses the same eligibility predicate
for both sums. It withholds both if even one pair is unresolved. A separate
proof can use the monthly controls when each count covers every date.
Equal partial counts could describe different dates.

| Query on the [2025 panel](../artwork/factory-2025.png) | Eligible | Rejected / inspected | Result |
| --- | ---: | ---: | --- |
| July, intact | 31 of 31 | 487 / 38,276 | `VERIFIED` 1.2723% |
| July after erasing June 10–11 and July 10–11 | 31 of 31, 29 directly read | 487 / 38,276 | `VERIFIED` 1.2723% |
| July 10 after erasure | Pair unresolved | — | `UNKNOWN` |
| July 10 night shift | No shift records | — | `UNSUPPORTED` |
| Damaged July with month 7 and column 10 controls also lost | Unproven | — | `UNKNOWN` |
| January 5 shutdown | 1 of 1 | 0 / 0 | `UNKNOWN`, undefined rate |
| March, inspection count null on March 12 | 30 of 31 | 432 / 33,894 | `VERIFIED` 1.2746% |
| August, rejection count null on August 19 | 30 of 31 | 415 / 31,474 | `VERIFIED` 1.3185% |

The 29 visible July pairs alone give 446 / 35,057. Reporting that ratio
for the month would silently omit two dates. Both gold counts are 31,
so the remaining 41 rejects and 3,219 inspections belong to the same
cohort. The full-month ratio is provable even though the two individual
pairs are unresolved.

The checks also enforce produced ≥ inspected ≥ rejected. For a fully
numeric rectangle the ordered counts can be split
into nonnegative differences. Their feasible ranges must jointly fit the
per-cell capacity. This catches impossible combinations of individually
valid group totals.

Only after the SQL connections closed, the runner read the [withheld
CSV](../data/synthetic_manufacturing_2025.csv) and independently paired and
summed the rows in Python. All five numeric or zero-denominator checks
matched. Moving one rejection in opposite directions across the two rows
preserves every surviving group and flower. The two checked completions
allow **27 or 28 rejects from 1,989 inspections** on July 10. Neither
daily count is selected as the answer.

## What the gold borders cost

The [comparison](../tools/measure.py) uses the same dates, four signed or
unsigned integer fields and source nulls in each format. The run used
Python 3.12.14 and Pillow 13.0.0 on Linux x86-64. Encode starts with typed
rows and ends with bytes in memory. Decode returns typed rows. The PNG
work includes rendering or checking the artwork, controls and evidence.
Each time is the median of three runs after one warm-up, measured with
`perf_counter_ns`. This excludes disk I/O, isolation, startup and answer
comparison. These timings vary by host.

| Calendar | Rows | Format | Bytes | Encode ms | Decode ms | Row mismatches |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Surat 2024 | 366 | CSV | 9,956 | 0.394 | 0.544 | 0 |
| Surat 2024 | 366 | PNG | 1,431,231 | 774.028 | 379.634 | 0 |
| Surat 2024 | 366 | Parquet | 5,081 | 0.637 | 1.343 | 0 |
| Surat 2025 | 365 | CSV | 9,929 | 0.604 | 0.548 | 0 |
| Surat 2025 | 365 | PNG | 1,582,761 | 888.389 | 418.575 | 0 |
| Surat 2025 | 365 | Parquet | 5,103 | 0.701 | 3.086 | 0 |
| Factory 2024 | 366 | CSV | 9,478 | 0.432 | 0.472 | 0 |
| Factory 2024 | 366 | PNG | 1,434,162 | 784.666 | 360.200 | 0 |
| Factory 2024 | 366 | Parquet | 5,035 | 0.502 | 1.176 | 0 |
| Factory 2025 | 365 | CSV | 9,450 | 0.330 | 0.435 | 0 |
| Factory 2025 | 365 | PNG | 1,432,874 | 735.674 | 399.473 | 0 |
| Factory 2025 | 365 | Parquet | 5,019 | 0.557 | 1.716 | 0 |

All 12 comparisons ran. Every decode, including warm-up, matched its
source. CSV used UTF-8 with LF and empty nulls. Parquet used date32,
nullable int16, one row group, Zstandard level 3, no dictionary and a
single-threaded read. PNG used 5120 × 1920 RGB, compression level 6.
Across 1,462 dates, CSV was fastest here at 38,813 bytes total. Parquet
was smallest at 20,238 bytes. PNG used 5,881,028 bytes, **151.5× CSV**
and **290.6× Parquet**. Only PNG carries the artwork, checks and controls.
The separate [CSV of controls](../data/synthetic_controls.csv), including
annual cross-checks, adds 36,888 bytes if retained alongside a table.

Each panel has 43 gold controls, each with four 37-bit pairs, four padding
bits and a 16-bit check. Together they use **903 bytes** before rendering,
compared with 2,190 bytes of measurement payload for 365 days. To isolate
the net PNG cost, restore just the underlying ornament in the two control
strips. Keep the dimensions, palette, header, flowers and compression fixed.
Decode the comparison copy and require identical rows and all 43 controls
absent. These copies serve only to measure space.

| Calendar | PNG bytes without control stitches | Extra PNG bytes with controls |
| --- | ---: | ---: |
| Surat 2024 | 1,408,289 | 22,942 |
| Surat 2025 | 1,560,081 | 22,680 |
| Factory 2024 | 1,415,128 | 19,034 |
| Factory 2025 | 1,412,830 | 20,044 |

The stitches added **84,700 bytes** across the four panels, about 1.44%
of their combined size. The underlying image accounts for most of the
storage cost. The [optional Day 4 weighted experiment](STATUS.md#reinforcement-cost-and-scope)
is separate.

## Review and limits

Codex inspected the [teal preview](../artwork/preview-lagoon.png),
[maroon preview](../artwork/preview-lac.png) and [enlarged flower](../artwork/motif.png)
during Day 5. Both previews read as patterned textiles. The indigo field,
repeated gold flowers, padding diamonds, two control borders and three
paisleys are distinguishable at presentation size. The enlarged flower
shows individual stitch directions. Decoding requires the full-resolution
panel. Physical textile performance remains untested. Human feedback was
unavailable.

The rerun validated both profiles in ordinary and leap years. The 12 blind
calendars yielded 17,544 matching fields and 2,064 matching control pairs.
All 496 erased July fields matched withheld data. The two four-hole panels
had identical surviving pixels. Without PNGs, the numeric solver recovered
5,848 fields in 48 month trials and another 5,848 in 1,462 single-date trials,
with zero wrong repairs in either series.

**No pilot blocker remains.** The result assumes readable, correctly
oriented PNGs, identifiable erasures, trusted checks and enough surviving
controls. Checks detect damage but cannot authenticate a deliberate rewrite.
The templates cover the cases here. They do not establish arbitrary SQL
semantics, general repair of missing groups or performance at production
scale. A 365- or 366-row example cannot predict any of those. The pilot
ends here for the owner's decision.
