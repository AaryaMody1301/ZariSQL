# ZariSQL calendar and visible PNG format · Version 1

To read a panel from pixels alone, start with the [pixel map](#pixel-map).
The calendar and field tables below define the meaning of the recovered integers.
The visible layout is fixed for this pilot. The [reader output](#reader-output)
keeps missing evidence separate from verified source nulls.

A profile-year has one record per Gregorian date. Rows 1–12 represent months
and columns 1–31 represent the day of the month. The logical cell for March 7
is row 3, column 7. Python uses zero-based indices, so this is `grid[2][6]`.

## Source records

Each `synthetic_<profile>_<year>.csv` has a header, a `date` in `YYYY-MM-DD`
form and four fields in the order below. The writer emits UTF-8 without a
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

| Position | Field | Meaning at the target time |
| --- | --- | --- |
| 1 | `forecast_24h_tenths_c` | Forecast made 24 hours earlier |
| 2 | `forecast_72h_tenths_c` | Forecast made 72 hours earlier |
| 3 | `forecast_168h_tenths_c` | Forecast made 168 hours earlier |
| 4 | `era5_tenths_c` | Synthetic ERA5-style reference |

The synthetic generator adds integer noise to an invented monthly baseline,
then perturbs the reference separately at each lead. These values support
format tests only. Data from the live availability check never enters them.

### Manufacturing

The profile `manufacturing` represents a fictional factory's daily summary.

| Position | Field | Unit | Inclusive range |
| --- | --- | --- | --- |
| 1 | `units_produced` | Units | 0–4094 |
| 2 | `units_inspected` | Units | 0–4094 |
| 3 | `units_rejected` | Units | 0–4094 |
| 4 | `downtime_minutes` | Minutes in the day | 0–1440 |

Known counts must satisfy produced ≥ inspected ≥ rejected. If inspections
are unknown, rejections still cannot exceed known production. The examples
have Sunday shutdowns and use no employer data.

### Reproducible examples

Each profile-year has a private Python random generator. Its seed is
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
8-bit RGB PNG containing only IHDR, IDAT and IEND chunks. The pallu with
three mango-shaped ornaments is on the right. The horizontal band of small
flowers is at the top. Do not rotate, mirror, crop or resample. A thumbnail
or enlarged detail cannot substitute for the original.

Use zero-based pixel coordinates measured from the upper left. Positive x
points right, positive y down. Gregorian months `m` and day numbers `d`
are **one-based**. All tile rectangles include their left and top edges and
exclude their right and bottom edges.

| Region | Centre in pixels | Contents |
| --- | --- | --- |
| Header at the border junction | (4160, 1792) | 168 stitches |
| Day at row m, column d | (192 + 128(d − 1), 256 + 128(m − 1)) | One marker, then 48 data and 16 local check stitches for a real date |
| Right gold border, month m | (4160, 256 + 128(m − 1)) | 168 stitches |
| Bottom gold border, day d | (192 + 128(d − 1), 1792) | 168 stitches |

Each centre `(x, y)` owns `[x−64, x+64) × [y−64, y+64)`. All 372 calendar
positions together occupy `[128, 4096) × [192, 1728)`. The pallu, outer
rails, repeating ornament and weave texture carry no extra data. Ignore
filenames, palette, fonts and neighboring panels. The source CSVs, generator,
previews and other copies of the original are outside the reader's evidence.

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
`abs(u − v) <= 1` for zero or `abs(u + v) <= 1` for one. The windows have
two solid tones. Their geometry alone identifies the bit. Reject a flat,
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

| Bytes | Meaning | Allowed in version 1 |
| --- | --- | --- |
| 0–3 | Signature | `5A 41 52 49` (ASCII ZARI) |
| 4 | Layout version | `01` |
| 5 | Profile | `01` Surat weather or `02` manufacturing |
| 6–7 | Gregorian year | Unsigned 1–9999 |
| 8 | Origin | `01` synthetic |
| 9 | Protection | `01` basic row and column controls |
| 10 | Bits per petal | `0C` (12) |
| 11–18 | Four two-byte field descriptors | North, east, south, west |
| 19–20 | Header check, outside H | CRC of bytes 0–18 |

A descriptor has a field ID and a unit/scale byte. The upper nibble gives
the unit (1 degrees Celsius, 2 units, 3 minutes). Divide the signed or
unsigned **source integer** by 10 raised to the lower nibble for display.
Use unscaled source integers for all sums.

| Profile | North | East | South | West |
| --- | --- | --- | --- | --- |
| Weather | `01 11` 24 h | `02 11` 72 h | `03 11` 168 h | `04 11` ERA5-style |
| Manufacturing | `05 20` produced | `06 20` inspected | `07 20` rejected | `08 30` downtime |

Reject unknown or inconsistent descriptors, order, flags, year, signature
or version. A damaged header leaves the panel unidentified. Never infer a
profile or year from the artwork.


### Day flowers

Read the central stitch at the tile centre. A zero marks a real day. A one
marks a padding diamond, which has no payload or local check. Verify the
marker against the Gregorian date implied by H, m and d. For example,
February 29 at (3776, 384) is a flower in 2024 and a diamond in 2025.
February 30 at (3904, 384) is always a diamond. A real date with four
source nulls still has a zero marker and a fully checked payload.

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

Read each medallion's 152 body bits as four consecutive 37-bit pairs,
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

Here m and d are one unsigned byte each. H excludes its own CRC. No
check takes another block's measurements or check bytes as input. A
failed flower check makes its measurements untrusted. A failed control
check makes that control unavailable. A checksum can detect accidental
damage but cannot authenticate a measurement or establish recovery.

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

- `header` gives the version, synthetic origin, protection, profile, year,
  bit width and four field descriptors in clockwise order. Each descriptor
  has a name, display unit and decimal scale exponent. For example, a
  weather value of −3 with scale 1 represents −0.3 °C.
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
- `issues` lists the affected ISO date or control group, a code and a
  diagnostic. A disagreement between a checked border and intact cells
  gives `control_mismatch`. The reader keeps that group's four checked
  `[sum, count]` pairs in the issue's `pairs` field and omits the group
  from `controls`. This lets the adapter reproduce the conflict against
  intact rows. Failed checks and malformed blocks supply no pairs.
  The reader cannot establish which side caused the conflict. Only
  `status` equal to `ok` denotes a complete result.

For example, the 2025 weather panel has `[null, 302, 339, 296]` for
January 9 with evidence `["source_null", "value", "value", "value"]`.
Erasing that tile removes the row and leaves four `erased` states.
The reader does not estimate any missing measurement.
