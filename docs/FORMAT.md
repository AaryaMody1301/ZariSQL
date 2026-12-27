# Day 1 calendar contract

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

The planned right gold border will align one group of four pairs to each
month row. The bottom gold border will align another group to each
day-of-month column. Each group follows the source field order. Each pair
uses a signed 32-bit sum and an unsigned 5-bit count. Thus a group needs
148 bits. The largest possible monthly count is 31 and the largest column
count is 12. The largest nonnegative monthly sum is 31 × 4,094 = 126,914.
Weather sums lie between −31,000 and 31,000. These bounds fit without
rounding or wraparound. Day 1 defines the data carried by those borders.
Pixel placement and artwork are pending.

The file [synthetic_controls.csv](../data/synthetic_controls.csv) identifies
a pair by `profile,year,field,axis,index`. Its final columns are `sum` and
`non_null_count`. Axis `month` uses indices 1–12 and axis `day` uses 1–31.
Axis `year` uses index 0 for an independent annual cross-check. Annual
counts can reach 366 and are kept outside the five-bit border counts.

For each field, adding the 12 monthly pairs and adding the 31 column pairs
must both give the annual pair. The validator recomputes the complete
control file and compares its bytes. Matching totals alone cannot establish
that every original cell is unique or recoverable.
