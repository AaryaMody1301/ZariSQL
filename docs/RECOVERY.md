# What the remaining pixels prove

A readable version 1 PNG can lose a whole flower and still identify the
missing date. The experiment covers these addressable erasures. It needs
a checked header and reliable border groups. It does not repair a file
that the PNG reader cannot open.

## Layout 2 recovery lab

Use the [local app](../README.md#phase-03-browser-decoder). The **Basic**
and **Reinforced W1** buttons load separately encoded synthetic weather
panels from [the lab directory](../web/public/lab/). Both start with
witness A below. W1 uses the [layout 2 header and rail](FORMAT.md#w1-for-layout-2).
Earlier layout 1 examples and their pilot packet conventions follow
in the rest of this guide.

1. Open **Basic**. With July 10 selected, choose **Erase month**. Each
   day column has one hole. Its remaining sum and count restore all 124
   fields. Break the day border for July 10. The month total now recovers
   July 10 after the other 30 days return.
2. **Reset**, then **Erase four**. The four missing dates span the same
   two months and two day columns. All 16 fields stall. The two verified
   weather witnesses below prove opposite answers to the 34 °C question.
   The lab checks the dates and residuals before showing this example.
3. Keep June 10 selected. The June sum for the first field is still
   exactly 9,824 tenths from the checked month border. **Break day border**
   leaves that proof intact. **Break month border** as well. June 10
   is now unconstrained on both axes. Changing that one value by a tenth
   preserves every remaining control and changes June's sum. The lab
   reports unknown. Its simple sum display uses a checked month control
   or complete readings. Other cases can have proofs beyond this rule.
4. Clear the session and open **Reinforced W1**. Erase the same four.
   The extra equations recover 16 fields. Break June's W1 border.
   July's equations and the day controls still suffice. Break July's
   W1 border too and all 16 fields stall again.
5. Try **Erase day**, or set an integer seed and erase 12 distinct direct
   days. **Flip reading bit** changes one north stitch while leaving the
   old check in place. That failed reading remains unavailable. A uniform
   128 × 128 erasure replaces the entire motif including its local CRC.
   Structural padding stays out of the selection.

**Reset** opens the initial file unchanged. **Replay** reapplies recorded
pixel edits to a fresh copy. A new edit after reset starts a new sequence.
The interface holds the original blob for these operations. It writes
a new RGB8 PNG, sends only those bytes to a new worker, then discards
the worker. **Save copy as PNG** preserves the damage. Import it into a
clean tab to repeat the inference without the edit history. A broken
PNG container can prevent all reading.

**Evidence JSON** contains the checked header, assumptions, issue locations,
input grids, original observation states, all findings, supporting records
per inference, edits and the selected first-field aggregate. Interpret
coordinates and residuals using the [core contract](CORE.md#contract).
The CSV and JSON in Daily readings still report direct observations only.
A recovered source null has `state="recovered"` and `source_null=true`.
An unavailable field has no established null status.

### Measured comparison

[Fourteen independent comparisons](phase-04.json) include both witnesses,
the Phase 01 collections and a synthetic factory with direct and recovered
nulls, zeros and a maximum month. All decisions preceded truth scoring.

| Witness A, 2025 | Basic | Reinforced W1 |
| --- | ---: | ---: |
| Additional visible packet bytes | 0 | 252 |
| Original PNG bytes | 1,546,206 | 1,498,063 |
| July fields recovered / withheld | 124 / 0 | 124 / 0 |
| Four-tile fields recovered / withheld | 0 / 16 | 16 / 0 |

The 12 packets replace decoration within an unchanged canvas. For this
particular image and compressor, the reinforced PNG occupies 48,143 fewer
bytes. PNG size depends on pixel patterns. This measurement gives no
general storage or recovery guarantee.

## Inspect a repair

From the repository root, inspect the first field on July 10 in a saved
synthetic weather panel. This example calls the ordinary local reader.
The experiment runs the reader in a separate isolated process.

```sh
python -B - <<'PY'
from datetime import date
from zarisql.decode import read_panel
from zarisql.repair import recover_report

with open("artwork/day04/surat-2025-july.png", "rb") as panel:
    evidence = read_panel(panel)
print(recover_report(evidence)[date(2025, 7, 10)][0])
PY
```

The answer is 324 tenths of a degree (32.4 °C), recovered in the first
round from column 10. For the [2024 factory image](../artwork/day04/factory-2024-july.png),
the first field on July 10 instead has a recovered source null.

## One missing contribution

The [solver](../zarisql/recovery.py) operates on a single field at a time.
A point is a row and column. Omit non-dates and unavailable controls.
Use an integer for a direct value, `None` for a known source null,
`Gap.ERASED` for a removed measurement and `Gap.DAMAGED` for evidence
that failed a check. The calendar adapter supplies the field bounds.

| State | Meaning |
| --- | --- |
| `direct` | Observed integer or verified source null |
| `recovered` | An integer or source null determined by surviving controls |
| `unresolved` | No supported singleton deduction, or damaged evidence |
| `inconsistent` | Contradictory evidence. Do not use a proposed value |

For each reliable row or column, subtract known integers from its sum
and their number from its valid count. A direct null subtracts neither.
With a single erased field remaining, the residual pair determines the result.

| Remaining sum | Remaining count | Result |
| ---: | ---: | --- |
| 0 | 1 | Numeric zero |
| 0 | 0 | Source null |
| An allowed integer | 1 | That integer |
| Any other combination | | Inconsistent |

A group with several gaps must still admit the remaining count and a sum
within the bounds for that many valid measurements. Compare row and column
deductions before applying a round. Repeat to a fixed point. A recovered
field records the round and every supporting control, including support
inherited from earlier rounds. In a closed group of connected gaps, the
two axes must also agree on the total outstanding sum and count.

On contradiction, the solver withdraws provisional repairs for the field.
The adapter also checks known factory relationships and withdraws repairs
if assembling the fields creates an impossible row. A damaged local check
remains a separate condition. It prevents the experiment from treating
the flower as a clean erasure. Checks cannot authenticate a deliberately
rewritten, internally consistent set of values and controls.

## Why an entire July is recoverable

Every real day in a month has a different column. After removing July,
column 10 has July 10 as its sole unknown. Subtracting the other months'
contributions to day 10 determines that flower, independently for each
field. Apply the same rule to each of the 31 columns.

If column 10 is lost too, the other 30 columns still work. July's intact
row then resolves July 10 on the second round. If columns 10 and 11 are
both lost, the tested rule stops with two missing days. A stalled rule
alone proves neither uniqueness nor ambiguity.

## Why the four missing forecasts have a known mean

Take the first weather field, `forecast_24h_tenths_c`. The two complete
2025 panels differ only in that field on four dates. The table displays
the temperatures in °C.

| Completion | June 10 | June 11 | July 10 | July 11 | Mean | Reached 34 °C? |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| [A after erasure](../artwork/day04/four-a.png) | 30 | 34 | 34 | 30 | 32 | Yes |
| [B after erasure](../artwork/day04/four-b.png) | 32 | 32 | 32 | 32 | 32 | No |

The experiment weaves each complete table first, using the same header,
source flags and ornament. It then covers each entire 128 × 128 tile,
including its marker, buds and local check. The two saved RGB arrays
match pixel for pixel. Both complete tables satisfy the profile, every
surviving measurement, every validity state and all 43 border groups.

From the damaged panel alone, subtract the visible June and July values
from their border pairs. Each month has **640 tenths and two known
contributions** left. Day columns 10 and 11 give the same pairs. Using
the two disjoint rows, the sum is 1,280 tenths and the count is four.
Thus every completion averages 1,280 ÷ 4 ÷ 10 = **32 °C**. The columns
cross-check those totals and must not be added a second time.

A and B give opposite answers about 34 °C. That disagreement proves the
threshold claim is undecidable from this basic evidence. The basic solver
leaves all 16 lost fields unresolved. The two witnesses establish ambiguity
for the four selected forecasts only. Four losses in distinct columns can
each be singletons.

## Separate weighted experiment

This section describes the layout 1 pilot.

The optional W1 experiment adds 12 medallions to a separate copy's
decorative right rail **before** erasure. Each month holds a second pair
per field. For day number d, a present value v contributes d × v to the
weighted sum and d to the weighted count. A null contributes neither.
The basic header, flowers and ordinary controls stay unchanged.

For two lost positions i < j, subtract visible contributions from both
pairs. If S is the ordinary residual sum and W is its weighted counterpart,
the second contribution is (W − i × S) ÷ (j − i). Subtract it from S to
obtain the first. Solve the count pair the same way. Reject remainders,
invalid validity flags, nonzero contributions for nulls and values outside
bounds. The harness checks the completed calendar against all ordinary
and weighted evidence before comparing against withheld truth.

For June 10 and 11, the first pair in A gives 10 × 300 + 11 × 340 = 6,740
weighted tenths. In B it gives 6,720. The extra stitches now distinguish
the two answers. This trial covers exactly two erased days per affected
month with intact ordinary and weighted controls. Three or more losses
can leave the equations insufficient. A broken W1 block rejects this
supplementary read. The ordinary reader can still read the basic evidence.

### W1 pixel layout

Use the [border geometry](FORMAT.md#border-and-header-anchors) at x = 5056
and the ordinary month centre y. Each 19-byte body begins with ASCII
`W1` and a one-byte month. Four consecutive 31-bit pairs follow in field
order, then four zero alignment bits. Each pair contains a 22-bit signed
two's-complement weighted sum and a 9-bit unsigned weighted count. The
maximum weight sum is 1 + … + 31 = 496. Even 4,094 × 496 = 2,030,624
fits the signed range. Append the usual two-byte CRC over the basic
header body followed by this 19-byte body. The tag identifies the
supplement separately from the underlying basic header.

The 12 blocks carry 252 bytes before rasterization. See the
[measured storage costs](STATUS.md#day-4-recovery) for the PNG overhead.
