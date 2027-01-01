# Which answers survive damage?

Open a panel in the [local browser app](../README.md#phase-03-browser-decoder),
expand **SQL workspace**, choose a question and press **Run SQL**.
Opening an image, choosing a preset or typing does not run SQL. The first
run starts a single-thread DuckDB worker. The editor shows the statement
used to retrieve evidence or calculate rows. Checked templates also run
the [margin query and consistency checks](../web/src/sql/proof.ts) before
issuing a result.

Select a result row's **Locate** or date-count button to highlight its
contributors on the current saree. Mint outlines mark linked dates, white
marks the selected tile and gold marks supporting controls. Choose a date
to see its native centre, direct or recovered state and residuals. **View
day stitches** opens the same position in the original pixel inspector.
Each centre owns the [128 × 128 rectangle](FORMAT.md#pixel-map) starting
64 pixels above and to the left. The small map is a display copy only.

**Export result JSON** saves the statement, supporting query, engine,
header, answer, scoped evidence and participating coordinates or groups.
The verdict belongs to the answer within its stated scope. For example,
a verified average over four erasures does not verify those four daily
amounts. The existing Daily readings exports still contain only checked
observations. Illustrations never enter any table.

## Try the six statuses

Use the linked original PNGs at native size. Synthetic examples test
the logic without making claims about real forecast accuracy.

| Panel and action | Question | Result |
| --- | --- | --- |
| [Synthetic July erasure](../artwork/day04/surat-2025-july.png) · Jan 1 | Daily reading, 24 h | **VERIFIED** 30.2 °C from the flower |
| Same panel · Jan 9 | Daily reading, 24 h | **VERIFIED** source null, unavailable as a number |
| Same panel · July 10 | Daily reading, 24 h | **RECOVERED** 32.4 °C. Column 10 has 3,749 tenths from 12 dates. Subtract 3,425 from 11 dates. |
| [Four erased dates](../artwork/day04/four-a.png) · 24 h | Four holes · mean | **VERIFIED** 32 °C, with 1,280 tenths divided by four |
| Same panel | Four holes · tight cell ranges | **BOUNDED** −36.0 to 100.0 °C at each of the four dates |
| Same panel | Four holes · any ≥ 34 °C? | **UNKNOWN**. Two legal completions give opposite answers. |
| Generated `conflict.png` · July 10 | Daily reading | **INVALID**. Checked month and column imply 324 and 335 tenths respectively. |
| [Synthetic factory](../artwork/factory-2025.png) | Night shift reject rate | **UNSUPPORTED**. Only daily summaries exist. |

To generate the extra inputs including the contradiction, run
`python -B -m tools.phase05 --out build/phase05`. The conflict case swaps
a checked column from a different synthetic history after erasing July 10.
A failed CRC merely removes that block. A surviving contradiction withholds
numeric claims for the whole panel. CRCs cannot authenticate a consistent rewrite.

### Why the interval is tight

For two months and two columns, require exactly four clean unresolved
erasures. Each affected group must have a checked ordinary control,
two gaps and two residual numeric contributions. Subtract only direct
numeric readings. Write the two row remainders as T and B, the two column
remainders as L and R. Require T + B = L + R. The cells in order are

```text
x        T − x
L − x    B − L + x
```

Intersect the four integer domains to obtain the legal interval for x.
The browser also tries every x from −1000 to 1000 tenths, solves the
other three positions, checks both margins and records all four minima
and maxima. It checks agreement with the analytic interval at every x.
Every returned endpoint therefore has a feasible witness for this weather
field. Weather fields have no cross-field ordering rule. The [independent
small-domain test](../web/test/sql.test.mjs) varies all four cells freely.

For the pilot, T = B = L = R = 640. The two disjoint rows give the mean.
Adding the columns again would double count. Exactly 1,361 assignments
fit. Of these, 1,322 reach 34 °C and 39 do not. The two displayed examples
are possibilities, with no probability or preferred estimate attached.
The page withholds the interval for missing margins or uncertain validity.
The rectangle template applies to unresolved losses. Use the individual
readings after W1 has already resolved them.

## Tables and coverage

The schema comes from one checked profile. Dates use the Gregorian
`date_key DATE` and exclude padding. Weather columns are `forecast_24h`,
`forecast_72h`, `forecast_168h` and `reference` in `DECIMAL(5,1)` °C.
Factory columns are integer `units_produced`, `units_inspected`,
`units_rejected` and `downtime_minutes`.

| Relation | Meaning |
| --- | --- |
| `daily` | Authoritative dated readings. All four fields must be direct, including verified source nulls. |
| `recovered` | Fully resolved dates using at least one unique inference. |
| `available_daily` | Disjoint union of the preceding two views. Excludes every date still missing a field. |
| `evidence` | One row per real date and field. `amount` uses integer tenths, units or minutes. `observed` records the pixel evidence. `status` records direct, recovered, unresolved or inconsistent. `source_null` is true for an established null, false for a number and SQL NULL for unknown validity. `x,y` give the centre. |
| `horizons` | Three rows per available weather date with `lead_hours`, `forecast`, `reference` and `common_valid`. |
| `controls` | Surviving checked groups by `axis`, `idx` and `field` with `total`, `n` and centre. W1 stores weighted totals and weighted validity, never ordinary counts. |
| `margins` | Internal view comparing ordinary controls to direct contributions. |

A failed reading stays unavailable. A missing field contributes no
numeric value, but its evidence row remains. **Available rows only**
presets explicitly exclude unresolved dates. Their coverage is separate
from the panel banner. Null counts in coverage describe dates affected
by at least one source null among the selected fields. A recovered null
can determine eligibility. Zero is numeric.

For a whole selected month or day-of-month column, **SUM**, **COUNT**
and **AVG** use a single checked sum and non-null count when available.
Otherwise every relevant field must be direct or recovered. Count zero
is a verified count. An all-null sum or average has no numeric answer.
Extrema with unresolved inputs stay unknown. Weather numerator amounts
are in tenths and the display applies the factor of ten. Exact totals
and denominators remain in the export even when the display is rounded.

### Weather

The [Surat panel](../artwork/phase02/surat-2025.png) uses 09:00 UTC
ERA5 reanalysis as the reference. See [data credits](../data/README.md)
and [precision and alignment](INPUTS.md#surat-alignment-and-precision).
Cross-lead queries require the reference and all three forecasts on the
same date. They rank absolute misses by magnitude descending, then date
and lead ascending. The seven-day comparison requires a strictly smaller
absolute error than the one-day forecast.

Monthly metrics carry the pair count and integer totals of absolute,
squared and signed forecast-minus-reference errors. MAE and signed bias
divide their respective totals by ten times the count. RMSE takes the
square root of the mean square and divides by ten. A group with no common
dates labels the metrics unavailable. The hot-day example groups runs of
at least two consecutive reference values ≥ 34 °C. A gap or null breaks
the run. Coverage counts common dates out of the explicitly available
dates. In the 2025 Surat comparison all 365 were common.

### Factory decisions

Open [plant A](../artwork/phase02/plant-a-2025.png) and
[plant B](../artwork/phase02/plant-b-2025.png) separately. Use January
for **Monthly reject rate** and **Days above 5% rejects**.

| Synthetic plant | January rejects / inspected | Jan 1 | Jan 2 | Review above 5% |
| --- | --- | --- | --- | --- |
| A | 290 / 29,000 = 1% | 10 / 100 | 0 / 900 | Investigate Jan 1 |
| B | 290 / 29,000 = 1% | 1 / 100 | 9 / 900 | No daily alert |

The monthly decision is the same. Only A triggers the example daily
investigation rule. Averaging A's defined daily percentages would report
1.2667%. The template instead sums both counts over exactly the same
eligible dates. In March both plants have 30 non-null values per field
and just 29 matched dates, giving 344 / 34,400. This describes the matched
cohort only. February has zero inspections and an undefined rate.

When the pair mask is lost, the month control can establish the rate if
both counts equal the entire calendar length. Equal partial counts alone
cannot establish overlap. In the pilot's `masked.png` the checked July
controls prove 487 / 38,276 despite two unresolved July dates. July 10's
ratio remains unknown. Losing the July and day-10 controls removes that
monthly proof. Ordered count checks reject impossible factory margins.

## Editable SQL and operational limits

Choose **Custom SELECT** only on a complete or fully recovered panel.
For example, on weather data run

```sql
SELECT month(date_key) AS m, COUNT(reference) AS n, AVG(reference) AS avg_c
FROM available_daily
GROUP BY m
ORDER BY m
```

Even if a column is called `date_key`, arbitrary projections are
**UNSUPPORTED** for certification and have no automatic geometry link.
The editor accepts one short ASCII SELECT over one listed relation, simple
filters, arithmetic, grouping, sorting and a small function list. The
[execution code](../web/src/sql/database.ts) uses DuckDB tokenization,
checks the permitted structure and functions, then prepares a bounded
derived table with DuckDB's parser and binder. No arbitrary scripts,
joins, comments, quoted identifiers or table functions. Imports bind
values as parameters. The viewer renders text and exports JSON.

- Limits are 4,096 input characters, 512 tokens, 20 levels of parentheses,
  400 returned rows, 24 columns, 4,096 characters per cell, 256 KiB of
  serialized query rows and 1 MiB per evidence download. The viewer pages
  ten rows at a time. It marks truncation using a 401st probe row.
- Cold setup has 45 seconds. Runs have 12 seconds. Cancel, timeout, reset,
  replacement and clear discard the worker and in-memory database.
  DuckDB uses one thread, a 64 MB engine memory setting and no temp spill.
  This setting does not cap total browser or Wasm memory.
- The locked single-thread EH bundle requires browser WebAssembly
  exception handling. Vite builds the client, worker and Wasm under
  `/ZariSQL/` from the npm lock. Only the selected worker and Wasm are
  fetched on demand from the same installation. The tab reuses asset
  bytes across cold databases. No CDN or extension download is needed.
  The worker inherits page CSP, permits fetch only for its own Wasm blob
  and disables other network entry points. DuckDB external access and
  extension autoload and autoinstall are off and configuration is locked.

These are restrictions for local exploration. They provide no general
sandbox guarantee. Serve the built app locally for disconnected use.
The [recorded comparison](phase-05.json) and [reproduction steps](STATUS.md#phase-05-evidence-aware-sql)
cover fresh offline Chromium workers with only installed static assets.
