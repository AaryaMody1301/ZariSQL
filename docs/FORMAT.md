# ZariSQL calendar and visible PNG format · Layout 2

**Basic layout 2 is frozen.** The [pixel map](#pixel-map) and [header](#header-body-h)
define how to read a panel from pixels alone. The reader also accepts
the pilot's layout 1 with its original field descriptors. Both use the
same calendar, flowers, controls, checks and [evidence states](#reader-output).
The layout version is independent of the product milestone.

Download an unscaled 2025 PNG for [Surat](../artwork/phase02/surat-2025.png?raw=1),
[synthetic plant A](../artwork/phase02/plant-a-2025.png?raw=1) or
[synthetic plant B](../artwork/phase02/plant-b-2025.png?raw=1).
Follow the [offline commands](../README.md#rebuild-and-read-phase-02-offline)
to reproduce them. The reader takes one PNG. It never needs the manifest,
fixture directory, source rows, network, event history or expected answers.

![January 1 in Surat at six times actual size, showing petal order, values and binary stitches](../artwork/phase02/locator.png)

The separate guide magnifies one flower from the Surat original.
[Weather data by Open-Meteo.com](https://open-meteo.com/), NOAA NCEP and
Copernicus C3S / ECMWF under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See [credits and changes](../data/README.md).

A profile-year has one record per Gregorian date. Rows 1–12 represent months
and columns 1–31 represent the day of the month. The logical cell for March 7
is row 3, column 7. Python uses zero-based indices, so this is `grid[2][6]`.

## Source records

The [Phase 01 tables](INPUTS.md) and the pilot CSVs have a header, a
`date` in `YYYY-MM-DD` form and four fields in the order below.
The writer emits UTF-8 without a
byte order mark, comma separators and LF line endings including the last
record. Numeric fields use decimal integers with no whitespace, plus sign,
leading zeros, fractions or exponents. An empty measurement means source null.
The date is always required.

The generator writes dates in ascending order. Validation accepts any row
order and checks the header, width, dates, year, uniqueness, completeness,
integer ranges and relationships between known counts. A missing day is an
error even if every measurement on that date would be null.

### Surat weather

The profile `surat_weather` represents 2 m air temperature valid at 09:00 UTC
each day in Surat. Every field uses **integer tenths of °C**, from −1000 to
1000 inclusive. For example, 302 means 30.2 °C.

| Petal | Phase 01 column | Pilot and grid field | Meaning |
| --- | --- | --- | --- |
| North | `forecast_24h` | `forecast_24h_tenths_c` | 24-hour lead |
| East | `forecast_72h` | `forecast_72h_tenths_c` | 72-hour lead |
| South | `forecast_168h` | `forecast_168h_tenths_c` | 168-hour lead |
| West | `reference` | `era5_tenths_c` | ERA5 reanalysis or its example counterpart |

In series `surat` the leads are the provider's fixed Previous Runs offsets.
The time is the valid time. Exact issue times are unavailable. The request
point and the returned model grids differ. See [alignment and rounding](INPUTS.md#surat-alignment-and-precision).
The pilot uses invented values and an ERA5-style reference.

### Manufacturing

The profile `manufacturing` represents one plant's local business date.
Both column and grid names follow this clockwise order starting at north.

| Position | Field | Unit | Inclusive range |
| --- | --- | --- | --- |
| 1 | `units_produced` | Units | 0–4094 |
| 2 | `units_inspected` | Units | 0–4094 |
| 3 | `units_rejected` | Units | 0–4094 |
| 4 | `downtime_minutes` | Minutes in the day | 0–1440 |

Use the same plant and date for all production and inspection counts.
Rejected units belong to that day's inspected cohort. Known counts must
satisfy produced ≥ inspected ≥ rejected. If inspections are unknown,
rejections still cannot exceed known production. The examples use no
employer data and contain no shift or event history.

### Reproducible examples

`python -B -m tools.phase02 --out build/phase02` checks the canonical
CSV bytes against the Phase 01 manifest **before encoding**. It draws
three panels, compares each read with the original table and repeats
after creating a fresh PNG from just the decoded RGB array. A separate
grouping of the input dates checks every control without the solver.
See [measurements](../artwork/phase02/verification.json).

The older `python -m zarisql.weave` command builds layout 1 from the
synthetic pilot CSVs. Each pilot profile-year has a private Python
random generator. Its seed is
`2 × year` for weather and `2 × year + 1` for manufacturing. The generator
sets one field to null on each of four dates after drawing the values.
Positions 1–4 are missing on January 9, March 12, August 19 and November 24
respectively. These dates are fixture choices. The validator accepts other
null patterns, including an entirely null day.

## Cell states and bit budget

A real day reserves **four 12-bit fields**, or 48 payload bits. The 12-bit
space has 4,096 possible codes. Weather uses the signed integer value plus
1,000, giving codes 0–2000. Factory fields use their values directly. Code
4095 is reserved for a source null in every field. Reject any other code
outside the field's allowed range. The CSV and the totals always use the
original integer units, without the weather storage offset.

| State | Calendar representation | Effect on a field's sum and count |
| --- | --- | --- |
| Known zero | Integer `0` | Add 0 and increment the count |
| Source null | `None` inside a real day's tuple | Add nothing and leave the count unchanged |
| Non-date | `Slot.NON_DATE` in a position such as April 31 | Exclude the entire position |
| Erasure | `Slot.ERASED` where a real day's evidence was lost | Original values and null status are unknown. Reject any attempt to recompute source controls from that damaged grid. |

Non-dates and erasures are whole-cell states outside the field codes. Neither
can appear as a source row. A normal year has 365 dates and 7 padded positions.
A leap year has 366 dates and 6 padded positions.

The core contains **365 × 4 × 12 = 17,520 bits** in a normal year.
Each additional bit below has its own visible stitch. The totals count
only sampled symbols in basic layout 2.

| Function | Normal year | Leap year |
| --- | ---: | ---: |
| Core field codes | 17,520 | 17,568 |
| Calendar markers | 372 | 372 |
| Orientation | 8 | 8 |
| Header body | 152 | 152 |
| Header check | 16 | 16 |
| Local day checks | 5,840 | 5,856 |
| Redundant sums and counts | 6,364 | 6,364 |
| Alignment in controls | 172 | 172 |
| Local control checks | 688 | 688 |
| **Total** | **31,132** | **31,196** |

Layout 1 omits the eight orientation bits. The unpacked RGB raster is
29,491,200 bytes in either layout. The published 2025 PNGs occupy
1,552,767 bytes for Surat, 1,417,273 for plant A and 1,417,888 for plant B.
PNG size depends on the artwork and encoder. These measurements describe
those files only.

## Controls and visible gold borders

For each field separately, **sum** is the exact integer sum of known
measurements and **count** is the number contributing. The pair for an
all-null group is `(0, 0)`. A known sum of zero can have a positive count.

The right gold border aligns one group of four pairs to each
month row. The bottom gold border aligns another group to each
day-of-month column. Each group follows the source field order. Each pair
uses a signed 32-bit sum and an unsigned 5-bit count. Thus a group needs
148 bits. The largest possible monthly count is 31 and the largest column
count is 12. The largest nonnegative monthly sum is 31 × 4,094 = 126,914.
Weather sums lie between −31,000 and 31,000. These bounds fit without
rounding or wraparound. The largest column sum is 12 × 4,094 = 49,128.
Downtime sums are at most 44,640 per row or 17,280 per column.

The file [synthetic_controls.csv](../data/synthetic_controls.csv) identifies
a pair by `profile,year,field,axis,index`. Its final columns are `sum` and
`non_null_count`. Axis `month` uses indices 1–12 and axis `day` uses 1–31.
Axis `year` uses index 0 for an independent annual cross-check. Annual
counts can reach 366 and are kept outside the five-bit border counts.

For each field, adding the 12 monthly pairs and adding the 31 column pairs
must both give the annual pair. The validator recomputes the complete
control file and compares its bytes. Matching totals alone cannot establish
that every original cell is unique or recoverable.

## Pixel map

Use one unscaled **5120 × 1920** panel. The writer emits a flat, opaque,
8-bit RGB PNG containing only IHDR, IDAT and IEND chunks. No palette,
alpha, ancillary chunks, second image or trailing bytes are allowed.
The pallu sits at the right. Layout 2 places a field legend between two
mango ornaments, labels the calendar axes and adds a compass at top left.
Layout 1 has three mango ornaments. Keep the panel upright. A 90° or 270°
rotation has the wrong dimensions. Turning 180° or mirroring moves the
header away from its required anchors. Reject these inputs without
resampling or trying other orientations.

Use zero-based pixel coordinates measured from the upper left. Positive x
points right, positive y down. Gregorian months `m` and day numbers `d`
are **one-based**. All tile rectangles include their left and top edges and
exclude their right and bottom edges.

| Region | Centre in pixels | Contents |
| --- | --- | --- |
| Compass in layout 2 | (64, 128) | 8 orientation stitches |
| Header at the border junction | (4160, 1792) | 168 stitches |
| Day at row m, column d | (192 + 128(d − 1), 256 + 128(m − 1)) | One marker, then 48 data and 16 local check stitches for a real date |
| Right gold border, month m | (4160, 256 + 128(m − 1)) | 168 stitches |
| Bottom gold border, day d | (192 + 128(d − 1), 1792) | 168 stitches |

Each centre `(x, y)` owns `[x−64, x+64) × [y−64, y+64)`. All 372 calendar
positions together occupy `[128, 4096) × [192, 1728)`. The top and bottom
64-pixel trims have no samples. The day labels run at y = 128 and month
labels at x = 64. The pallu occupies x = 4224–4991 with the title and
credits above and below the ornament. Keep every 7 × 7 sample window,
including its one-pixel quiet ring, free of decoration. Outside these
windows the artwork must be independent of daily measurements. The
legend, attribution and date labels are for people. Ignore filenames,
palette, fonts and neighboring panels.

### Orientation and reinforced controls

For layout 2 read eight anchors in the compass rosette, clockwise from
north, in this absolute order. Require `11010010` (hex `D2`) for basic
or `11010011` (hex `D3`) for reinforced protection.
A broken or incorrect orientation mark invalidates the header.

```text
(64,88) (92,100) (104,128) (92,156) (64,168) (36,156) (24,128) (36,100)
```

The rail `[4992, 5120) × [192, 1728)` contains twelve 128 × 128
slots centred at `(5056, 256 + 128(m − 1))`. In layout 2 protection
`01` these are ornament only. Basic readers ignore the rail and writers
must place no further facts, controls or digests there or in the pallu.

#### W1 for layout 2

Protection `02` uses the same medallion anchors and bit order as an
ordinary border at each of those centres. Use the original validated
month to form each 21-byte packet before any losses.

| Bytes | Content |
| --- | --- |
| 0–2 | ASCII `W1`, then binary month `01` through `0C` |
| 3–18 | Four consecutive 31-bit pairs in petal order, then four zero low bits |
| 19–20 | Big-endian CRC-16 using the normal parameters over the 19-byte header body H followed by packet bytes 0–18 |

Write each pair most significant bit first. Store `Σ d × value` as a
22-bit two's complement integer and `Σ d` as a 9-bit unsigned integer,
over non-null readings only. Here `d` is the original one-based day.
Use signed integer tenths of °C or factory units and minutes. A valid
zero contributes its day to the second sum. For a month of length L,
check the second sum against `L(L+1)/2` and the first against that
sum times the field limits. The largest weight total is 496 and
`4094 × 496 = 2,030,624` fits below 2,097,152. The weather minimum
is −496,000. Each packet has its own check, including the validity bits.
Reject a bad tag, swapped month, padding, range or checksum locally.

The header change also binds flowers and ordinary controls to the new
mode. Never mix modes or append weights to a damaged panel. The earlier
layout 1 W1 experiment still requires its explicit pilot reader. See the
[grid equations](CORE.md#contract) and [loss experiment](RECOVERY.md#layout-2-recovery-lab).

### One stitch

Sample all 49 pixels at integer offsets `(u, v)` from −3 to +3 inclusive
about the specified anchor. The background is the color of the outer ring.
The inner thread forms one of these two masks. Here `#` is the contrasting
thread and `.` is background.

```text
0           1
.......     .......
.##....     ....##.
.###...     ...###.
..###..     ..###..
...###.     .###...
....##.     .##....
.......     .......
```

The 13 thread pixels satisfy `max(abs(u), abs(v)) <= 2` and either
`abs(u − v) <= 1` for zero or `abs(u + v) <= 1` for one. Use the exact
RGB triples at `(−3,−3)` and `(0,0)` as background and thread. For channel
differences thread minus background, require
`abs(77 ΔR + 150 ΔG + 29 ΔB) >= 96 × 256`. Either polarity works.
The reference colors are `#161834` and `#FFD681`. The slant alone gives
the bit. Require zero mismatched pixels out of 49. Reject a flat,
broken or ambiguous window instead of choosing the nearest bit. Check for a
whole-tile erasure first. Decorative layers are drawn before the full windows
are replaced. The windows never overlap.

Read all bit sequences **most significant bit first**, with big-endian bytes.
Stitches keep their slant relative to the page even when their anchors rotate.

### Border and header anchors

Read the header first. The header and each control medallion have the same
14 rows of stitches. Top to bottom, their widths are

```text
6  8  10  12  14  16  18  18  16  14  12  10  8  6
```

For row `r` from 0 to 13 with width `n`, visit column `j` from 0 to `n−1`.
Add the following offsets to that medallion's centre, in row-major order.

```text
dx = 7 * (j - n/2) + 3
dy = 7 * r - 46
```

The first header anchor is (4142, 1746). Every medallion consists of a
19-byte body and two check bytes. The extreme sampled pixels relative to its
centre are x = −63 through +62 and y = −49 through +48.

### Header body H

Validate the header check before interpreting any other block. Byte offsets
are zero-based. Hexadecimal byte strings below omit the `0x` prefix.

| Bytes | Meaning | Allowed in layout 2 |
| --- | --- | --- |
| 0–3 | Signature | `5A 41 52 49` (ASCII ZARI) |
| 4 | Layout version | `02` |
| 5 | Profile and schema ID | `01` Surat weather or `02` manufacturing |
| 6–7 | Gregorian year | Unsigned 1–9999 |
| 8 | Origin | `01` synthetic, `02` real, `03` custom |
| 9 | Protection | `01` basic row and column controls or `02` reinforced with W1 |
| 10 | Bits per petal | `0C` (12) |
| 11–12 | Requested latitude | Signed hundredths of a degree |
| 13–14 | Requested longitude | Signed hundredths of a degree |
| 15–16 | Target | Unsigned minutes after UTC midnight or local-date sentinel |
| 17 | Site | `01` SURAT, `02` PLANT_A, `03` PLANT_B, `04` FACTORY |
| 18 | Source set | `01` OPEN_METEO, gfs_global, era5 in this order, `02` SYNTHETIC, `03` CUSTOM |
| 19–20 | Header check, outside H | CRC of bytes 0–18 |

Byte 5 fixes all four fields, their order, units, decimal scales, bounds,
storage offset and null convention. For profile `01` require exactly
`08 45 1C 73 02 1C` at bytes 11–16, corresponding to +2117, +7283 and
540 (21.17° N, 72.83° E, 09:00 UTC). Profile `02` has no geographic
point or UTC instant. Require `80 00 80 00 FF FF` (−32768, −32768, 65535)
for the local-date convention. Signed components use two's complement.
These are the only valid combinations with the other IDs.

| Series name | Profile | Origin | Site | Source set |
| --- | --- | --- | --- | --- |
| `surat` | 01 | 02 | 01 | 01 |
| `plant-a` | 02 | 01 | 02 | 02 |
| `plant-b` | 02 | 01 | 03 | 02 |
| `synthetic-weather` | 01 | 01 | 01 | 02 |
| `synthetic-factory` | 02 | 01 | 04 | 02 |
| `custom-weather` | 01 | 03 | 01 | 03 |
| `custom-factory` | 02 | 03 | 04 | 03 |

The dictionary is closed. Series, site and source tokens are case
sensitive and use 1–17 ASCII characters from `[A-Za-z0-9_-]`. Only the
listed names are defined. No variable-length strings enter the header.
The real source IDs describe requested models and the archive provider.
Origin is a declaration, without authentication. Synthetic and custom
examples make no claim of provider provenance.

The encoder API is `zarisql.weave.render(profile, year, records, palette,
series=...)`. Pass one listed series, one row per date as
`(date, (north, east, south, west))`, and palette `lagoon` or `lac`.
Use `None` for a source null. Add `reinforced=True` to render W1. Omit `series` only for the synthetic pilot.

#### Legacy layout 1

Require version `01` at byte 4, synthetic origin `01` at byte 8 and basic protection `01` at byte 9.
It has no compass requirement. Bytes 11–18 must instead equal the four
two-byte descriptors below, also the schemas implied by byte 5 in layout 2.
A descriptor has a field ID and a unit/scale byte. The upper nibble gives
the unit (1 degrees Celsius, 2 units, 3 minutes). Divide the signed or
unsigned **source integer** by 10 raised to the lower nibble for display.
Use unscaled source integers for all sums.

| Profile | North | East | South | West |
| --- | --- | --- | --- | --- |
| Weather | `01 11` 24 h | `02 11` 72 h | `03 11` 168 h | `04 11` reference |
| Manufacturing | `05 20` produced | `06 20` inspected | `07 20` rejected | `08 30` downtime |

Reject unknown or inconsistent descriptors, order, flags, year, signature
or version. A damaged header leaves the panel unidentified. Never infer a
profile or year from the artwork, or fall back to another layout after an error.

### Day flowers

Read the central stitch at the tile centre. A zero marks a real day. A one
marks a padding diamond, which has no payload or local check. Verify the
marker against the Gregorian date implied by H, m and d. For example,
February 29 at (3776, 384) is a flower in 2024 and a diamond in 2025.
February 30 at (3904, 384) is always a diamond. A real date with four
source nulls still has a zero marker and a fully checked payload.
A valid marker of the wrong kind or an unreadable padding marker is fatal.
A broken real-day marker invalidates that flower. Only a uniform tile counts
as a whole-day erasure.

For a flower, the north petal's twelve anchors are the following offsets,
read left to right on each line, starting at the tip.

```text
                    (0, -49)
           (-4, -42)       (4, -42)
(-8, -35)           (0, -35)          (8, -35)
(-8, -28)           (0, -28)          (8, -28)
           (-4, -21)       (4, -21)
                    (0, -14)
```

Apply `R(dx, dy) = (−dy, dx)` once for the east petal, twice for south
and three times for west. Transform the ordered offsets without sorting.
Concatenate north, east, south and west into the six-byte payload P.
There is no padding between the 12-bit codes.

Each diagonal bud carries four local check bits. Read the northeast bud
in this order, then apply the same rotations to the same ordered list for
southeast, southwest and northwest.

```text
(23, -31)  (31, -31)  (23, -23)  (31, -23)
```

These 16 bits form the day check. The marker is checked by the calendar
itself. Day sampling windows extend at most 52 pixels from the centre.
After verifying the check, classify code 4095 as null **before** any
offset conversion. For weather, subtract 1000 from codes 0–2000. Reject
2001–4094. For manufacturing, retain 0–4094 for counts and 0–1440 for
downtime. Reject 1441–4094 for downtime and enforce the known-count
relationships above. Never clip a value to fit.

### Gold controls

Read each ordinary medallion’s 152 body bits as four consecutive 37-bit pairs,
followed by four required zero bits. For each field in header order take
32 bits of two's-complement sum then 5 bits of unsigned count. For a raw
sum at least 2³¹, subtract 2³². The zero alignment bits are part of the
checked 19-byte body B. Stored counts cannot exceed the number of real
dates in that group. A count of zero requires a sum of zero. Other sums
must fall between the field minimum and maximum multiplied by the count.
Use these controls independently. No annual total or record digest is
stored elsewhere on the cloth.

### Check calculation

Each check uses CRC-16/IBM-3740 (CCITT-FALSE). Initialize to `FFFF`, use
polynomial `1021`, process the high bit first with no reflection, and apply
no final XOR. For each byte, XOR it into the high byte of the register.
Repeat eight times, shifting left by one and XORing `1021` if the old
high bit was set. Retain 16 bits after each step. ASCII `123456789`
gives `29B1`. Store the high byte first.

| Block | Input bytes in sequence |
| --- | --- |
| Header | H |
| Flower | H, `44` (D), m, d, P |
| Month | H, `4D` (M), m, B |
| Day-of-month column | H, `43` (C), d, B |
| Reinforced month | H, `57 31` (W1), m, 16 packed bytes including padding |

Here m and d are one unsigned byte each. H excludes its own CRC. No
check takes another block's measurements or check bytes as input. A
failed flower check makes its measurements untrusted. A failed control
check makes that control unavailable. These checks detect accidental
errors. CRC collisions, consistent rewrites of values and checks, and
alterations outside sampled regions can pass. A checked border can still
disagree with checked cells. No global fingerprint, repeated date values
or side channel can be consulted to settle a disagreement.

### Removing a whole day

To mark a real date erased, replace its entire 128 × 128 rectangle with
one uniform opaque color, for example RGB (20, 20, 20). Preserve every
pixel outside that rectangle and keep the original dimensions. A uniform
real-date tile denotes an erasure. It has no marker, petals or check. A
partial or malformed tile is damaged evidence, never a zero or a source
null. Do not recompute controls. For January 1 the exact rectangle covers
x = 128–255 and y = 192–319 inclusive. All four diagonal buds disappear
with the flower. Neither axis's border is touched.

## Worked examples

### Layout 2 reference vectors

Weather code 0 means −100.0 °C, 1000 means 0.0 °C and 2000 means
100.0 °C. Manufacturing zero is code 0. In either profile `FFF` is
a source null. The following complete packets include their final two
check bytes. The first line is the real panel. The others are synthetic
[weather](../tests/vectors/visible/weather.csv) and
[factory](../tests/vectors/visible/factory.csv) test inputs. A dash
means a source null.

| Series and date | Integer values N, E, S, W | P (hex) | CRC |
| --- | --- | --- | --- |
| surat 2025-01-01 | 309, 313, 323, 264 | `51 D5 21 52 B4 F0` | `60 2A` |
| synthetic-weather 2032-02-01 | −1000, −1, 0, 1000 | `00 03 E7 3E 87 D0` | `12 C8` |
| synthetic-weather 2032-02-02 | 0, 0, 0, 0 | `3E 83 E8 3E 83 E8` | `E8 C4` |
| synthetic-weather 2032-02-03 | —, —, —, — | `FF FF FF FF FF FF` | `49 37` |
| synthetic-weather 2032-02-04 | 302, 296, 256, 299 | `51 65 10 4E 85 13` | `13 27` |
| synthetic-factory 2031-02-01 | 4094, 4094, 4094, 1440 | `FF EF FE FF E5 A0` | `79 DB` |
| synthetic-factory 2031-02-02 | 0, 0, 0, 0 | `00 00 00 00 00 00` | `03 CA` |
| synthetic-factory 2031-02-03 | —, —, —, — | `FF FF FF FF FF FF` | `2C 74` |
| synthetic-factory 2031-02-04 | 120, 100, 10, 24 | `07 80 64 00 A0 18` | `55 1A` |

In the two test calendars every other date uses its February 1 values.
The [weather strip](../tests/vectors/visible/weather.png) and
[factory strip](../tests/vectors/visible/factory.png) each contain eight
128 × 128 crops in order from left to right. They show the compass, header,
February 1–4, February 30 padding and January control. The factory control
must yield three pairs of (126914, 31) followed by (44640, 31).
These strips and CSVs are test inputs only. The real panel headers are
also listed in the [comparison report](../artwork/phase02/verification.json).

```text
Surat    H + CRC   5a415249020107e902010c08451c73021c0101209d
Weather  H + CRC   5a415249020107f001010c08451c73021c01024789
Weather  Jan + CRC ffff86e8ffffffff0fc00000003e0000f231f0d160
Factory  H + CRC   5a415249020207ef01010c80008000ffff04023fc5
Factory  Jan + CRC 0001efc2f8000f7e17c0007bf0be00015cc1f0c769
```

### Pilot layout 1

Each row shows four source integers in clockwise order, six packed bytes
and the two local check bytes. A dash in the **values** column denotes a
source null. The two boundary cases use test inputs in place of February 1.

| Profile and date | Values | P (hex) | Check |
| --- | --- | --- | --- |
| Weather 2025-01-01, the [close-up](../artwork/motif.png) | 302, 296, 256, 299 | `51 65 10 4E 85 13` | `D4 94` |
| Weather 2025-01-09 | —, 302, 339, 296 | `FF F5 16 53 B5 10` | `13 65` |
| Weather 2024-02-29 | 258, 265, 300, 270 | `4E A4 F1 51 44 F6` | `FF 8B` |
| Factory 2025-01-05 | 0, 0, 0, 1440 | `00 00 00 00 05 A0` | `EB 2B` |
| Weather 2025-02-01 boundary case | −1000, −1, 0, 1000 | `00 03 E7 3E 87 D0` | `64 A9` |
| Factory 2025-02-01 boundary case | 4094, 0, —, 1440 | `FF E0 00 FF F5 A0` | `51 89` |

The 2025 weather header and January control below include their two check
bytes. The January pairs are (8400, 30), (8725, 31), (8675, 31) and
(8674, 31). The source null on January 9 affects only the first field.

```text
Header    5A 41 52 49 01 01 07 E9 01 01 0C 01 11 02 11 03 11 04 11 D7 43
January   00 00 20 D0 F0 00 01 10 AF C0 00 08 78 FE 00 00 43 C5 F0 3A F1
```

## Reader output

Pass an original PNG to `python -m zarisql.decode PANEL.png` or call
`zarisql.decode.read_panel(binary_stream)`. The reader caps input at
32 MiB. It checks the signature, exact dimensions, 8-bit RGB layout,
chunk lengths, ordering and chunk CRCs before handing the bounded file
to Pillow. A bounded zlib pass requires exactly the RGB bytes and
filter bytes for the declared interlace mode in one complete stream.
The fixed raster has 9,830,400 pixels. The header at the
published corner establishes orientation. The reader never searches for
a rotation, consults another panel or uses a filename to infer values.

| Exit | Meaning | Output |
| --- | --- | --- |
| 0 | `ok` | A complete JSON object on stdout |
| 1 | `damaged` | A partial JSON object on stdout with one or more issues |
| 2 | Rejected input | No table. A diagnostic on stderr identifies the file, header, date or padding fault |

The JSON keys are as follows.

- `header` gives the version, origin, protection, profile, year,
  bit width and four field descriptors in clockwise order. Each descriptor
  has a name, display unit and decimal scale exponent. For example, a
  weather value of −3 with scale 1 represents −0.3 °C. Layout 2 adds
  `series`, `location`, `sources`, `latitude_e2`, `longitude_e2`,
  `valid_minute_utc` and `columns`. The three numerical location and
  time attributes are JSON null for manufacturing. `columns` starts
  with `date` and gives the four Phase 01 column names in petal order.
  The existing `fields` descriptors retain the grid names in both layouts.
- `rows` maps each checked ISO date to four integers or verified JSON
  nulls. There is no row for a non-date or an unreadable flower.
- `evidence` maps every real date to four states in the same field order.
  `value` includes zero. Only `source_null` permits a null in `rows`.
  A uniform tile gives `erased`, a broken stitch gives `invalid_symbol`,
  a failed flower CRC gives `bad_check` and a forbidden value or count
  relationship gives `invalid_value`. All four states in a failed flower
  reflect its shared check boundary.
- `controls` has `month` and `day` maps. Keys are one-based decimal strings.
  Each group holds four `[sum, count]` pairs. Failed blocks are omitted.
  An intact group is also compared with the checked values. Groups
  spanning unreadable flowers keep their independently checked, bounded
  source controls. Equality with a partial sum is never required.
- For `protection` equal to `reinforced`, `weighted` maps decimal month
  keys to four weighted pairs. Omit failed packets. Retain checked
  disagreements with intact rows as constraints and report
  `weighted_mismatch` at `weighted/m`.
- `issues` lists the affected ISO date or control group, a code and a
  diagnostic. A disagreement between a checked border and intact cells
  gives `control_mismatch`. The reader keeps that group's four checked
  `[sum, count]` pairs in the issue's `pairs` field and omits the group
  from `controls`. This lets the adapter reproduce the conflict against
  intact rows. Failed checks and malformed blocks supply no pairs.
  The reader cannot establish which side caused the conflict. Only
  `status` equal to `ok` denotes a complete result.

For example, the pilot's synthetic 2025 weather panel has `[null, 302, 339, 296]` for
January 9 with evidence `["source_null", "value", "value", "value"]`.
Erasing that tile removes the row and leaves four `erased` states.
The reader does not estimate any missing measurement.
