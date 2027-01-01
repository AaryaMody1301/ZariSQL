# Recover a typed grid

The [core](../zarisql/core/) accepts one integer field and its surviving
controls. It does no I/O and uses only the Python 3.12 standard library.
From the checkout, `python -B -S -m tools.smoke` runs a non-calendar balance
and a two-day synthetic factory example without site packages. The
[example source](../tools/smoke.py) shows both inputs.

## Library example

This also works with only the installed wheel.

```python
from zarisql.core import Domain, Gap, Grid, Padding, solve

balance = Grid(
    Domain("balance", -10000, 10000, scale=2),
    {(2, 1): -250, (2, 2): Gap.ERASED, (2, 3): None, (2, 4): Padding.STRUCTURAL},
    {("row", 2): (125, 2)},
)
item = solve(balance)[2, 2]
assert (item.state, item.value, item.source_null) == ("recovered", 375, False)
assert item.trace[0].ordinary == (375, 1)
```

The row contains two valid amounts. Subtracting −250 from 125 leaves
375 cents for one valid position. The known null contributes neither
a value nor a count. The last position is outside the table.

## Contract

| Input | Meaning |
| --- | --- |
| `Domain(name, minimum, maximum, scale=0)` | A named field with inclusive integer limits. Divide by 10 raised to the nonnegative scale for display only. All arithmetic stays in stored units. |
| `Grid.cells` | Map unique `(row, column)` pairs of nonnegative integers to cells. A sparse table addresses exactly the supplied positions. Include every lost position explicitly. |
| Integer or `None` | A checked value, including zero, or a checked source null. Booleans and floats are invalid. |
| `Padding.STRUCTURAL` | An absent position such as February 31. It has no contribution, unknown or output. |
| `Gap.ERASED` or `Gap.DAMAGED` | An addressable loss or a failed integrity check. Both occupy unknown positions. Only an erasure can be repaired. |
| `Grid.controls` | Map `("row", r)` or `("column", c)` to `(sum, valid_count)` over that entire addressed group. Omit unavailable controls. Never reconstruct controls from a partial table. |
| `version="basic"` | Use ordinary controls only. |
| `version="W1", weighted=...` | Optional map with the same keys as a subset of ordinary controls. Each pair contains the weighted sum and sum of valid positions. A row uses the actual column index as weight, a column uses the row index. Never renumber after a loss. |

`solve(grid)` returns a new mapping of real points in ascending row and
column order. Keep input mappings stable while solving. The engine never
mutates them. Shape, domain, version and addressing errors raise
`ValueError`. A malformed numeric total or a contradiction between
otherwise well-shaped pieces of evidence gives an `inconsistent` finding.

For each group, subtract the known sum and number of known, non-null
values. A single missing contribution with remainder `(0, 0)` is null.
A remainder of `(0, 1)` is zero. W1 also subtracts known weighted
contributions. At two missing positions i < j, the second amount is
`(weighted_sum - i * sum) / (j - i)`. Apply the same split to valid
counts. Both splits must be integral, validity must be 0 or 1, null
contributions must be zero and every amount must fit the domain.

Controls are processed by axis name and index. Agreeing deductions from
one round take effect together. Repeat until no further deductions are
possible. Damaged members block deduction from their group. The engine
checks residual bounds, closed components of missing cells and conflicts
between proposals. A detected contradiction withdraws all repairs in that
field. Unaffected direct evidence is preserved. The checks are conservative.
A stalled system can still have additional constraints or undetected
contradictions. The engine makes no general feasibility or uniqueness claim.

| Finding | How to read it |
| --- | --- |
| `state`, `value` | `direct` and `recovered` expose an integer or null. `unresolved` and `inconsistent` retain the input for inspection. Never query those as known amounts. |
| `source_null` | True for a known source null, false for a known integer, otherwise unknown (`None`). |
| `step`, `controls` | Deductions start at round 1 and include earlier supporting groups. Unresolved cells list surviving axes in row, column order. |
| `trace`, `reason` | Local residual pairs, including W1 when available, and a reason for uncertainty or contradiction. A non-integer control can fail before a residual exists. |

For a contradiction after several rounds, the trace includes each supporting
control's residual **at the time it supplied a deduction**. A later check
of that control can have zero left. The conflicting controls show the
remainders at the time of failure. Both kinds appear in control order.

In the [portable case](../tests/vectors/inputs.json) `late_disagreement`,
column 11 first supplies 338 and row 7 supplies 324. At (6, 10), row 6
then requires 643 − 338 = 305 while column 10 requires 640 − 324 = 316.
The engine retains all four residuals and withholds all three erased
values in that field. The [adapter test](../tests/test_adapter_parity.py)
repeats this example with a masked table and visible pixels.

## Boundaries

- [The calendar adapter](../zarisql/repair.py) converts a typed masked date
  table and separately retained control blocks with `table_evidence`.
  Each date tuple and control block follows [profile order](FORMAT.md).
  Month and day are one-based. The caller supplies a single year and
  includes every real date covered by its totals, even if entirely lost.
- `report_evidence` converts a checked [reader report](FORMAT.md#reader-output).
  It requires every real date and checks the per-field evidence against
  the visible rows. Layout 2 selects W1 from its header.
  Only the layout 1 pilot needs a [separate reader](../zarisql/weighted.py)
  and explicit `version="W1"`. The reader never imports the solver.
  If an ordinary month fails, the calendar adapter uses its surviving
  W1 packet only to veto contradictions. Check the remaining weighted
  validity against attainable day subsets and the remaining amount
  against field bounds. An orphan packet cannot initiate a repair.
- When a checked border disagrees with a fully visible group, the adapter
  uses the disputed pairs only to check that group. A duplicate, a group
  with any gaps or an alleged mismatch that actually agrees is invalid
  input. Earlier reports can lack the pairs. In that case the adapter
  withholds all fields in the disputed group and all repairs on the panel.
  Decode the PNG again for field-level evidence.
- Both adapters return the same `CalendarEvidence`. Each grid in
  `.fields` has its own scale and limits. `.recover()` solves the fields
  and checks known factory counts in order. A violation withdraws
  tentative repairs across fields. Pilot callers can keep using
  `recover_fields`, `recover_report` and `zarisql.recovery.recover`.
- The [pilot SQL layer](../zarisql/queries.py) and [browser SQL workspace](SQL.md)
  handle query-level proofs, matched denominators and bounds independently.
  Acquisition, rendering, storage and display stay outside the engine.

## Portable cases and distribution

[Inputs](../tests/vectors/inputs.json) use `zarisql-grid-v1`. Each named
case has a domain, version, cells as `[row, column, value]`, ordinary
controls and optional weighted controls as `[axis, index, sum, count]`.
Use JSON integers, null, or the strings `erased`, `damaged` and `padding`.
Use unique coordinates and keys. The fixtures use exactly representable
integers. Implementations must preserve exact intermediate arithmetic.

[Expected results](../tests/vectors/expected.json) use `zarisql-results-v1`
and declare their column order. Each trace entry is
`[axis, index, residual_sum, residual_count]` with weighted remainders
appended for W1. The [test](../tests/test_core_vectors.py) solves the inputs
in both orders before reading expectations. The [TypeScript solver](../web/src/solve.ts)
implements this same contract for safe integer inputs and intermediates.
It rejects overflow. Both solvers check attainable weighted validity
for sparse day subsets up to position 31. The [browser tests](../web/test/recovery.test.mjs)
replay these cases in both orders and compare small W1 pairs against
independent enumeration. To reproduce a deduction, take each trace group
and the direct or earlier-round findings in it. The lab explicitly lists
these coordinates in the evidence download.

The local wheel contains only `zarisql/core/*.py` and package metadata.
The [isolation test](../tests/test_core_isolation.py) checks this boundary
and runs the code in fresh interpreters. Synthetic [CSV fixtures](../data/),
vectors, generator seeds, expected results and reports stay outside the
wheel. [Pilot images](../artwork/) are locally generated by the
[renderer](../zarisql/weave.py) and [damage trials](../tools/day04.py).
They remain separate review material. No external demo images were added.
No redistribution license is inferred for the artwork.
