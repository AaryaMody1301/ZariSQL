# Phase 03 · Browser reader

## Run locally

The [Vite app](../web/) needs a current browser with module workers,
`DecompressionStream`, `CompressionStream`, typed arrays and Canvas. The production build
includes the reader worker, local fonts and a pinned single-thread
DuckDB-Wasm bundle. The optional [SQL workspace](SQL.md) also requires
WebAssembly exception handling. Serve the contents of
`web/dist/` at `/ZariSQL/`. The [quick start](../README.md#phase-03-browser-decoder)
uses Vite's loopback preview. Use HTTP for loading modules. Opening
`index.html` directly from the filesystem is unsupported.

For development use `npm run dev` inside `web/`. The lockfile pins the
build tools and the OFL fonts DM Sans and Fraunces. Vite includes both
font licences with the build. After initially filling npm's local cache,
`npm ci --offline --ignore-scripts --no-audit --no-fund` works with
that cache on the same platform. No runtime installation of Python,
Node, a database or an encoder is needed in the browser.

## Read and inspect

![Local Plant B panel with January 3 selected, the east petal highlighted and the daily table visible](phase-03-reader.png)

The inspector shows 1,000 inspections on January 3 at synthetic plant B.
The east petal begins at pixel (497, 256) and reads `001111101000`.

1. Activate **Choose PNG** with Enter, drag a single PNG into the page, or
   select a sample. Only a sample button requests a PNG from the local
   static assets. The Phase 03 samples are [Surat](../artwork/phase02/surat-2025.png)
   and [synthetic plant A](../artwork/phase02/plant-a-2025.png).
   [Plant B](../artwork/phase02/plant-b-2025.png) also works as a local file.
2. Check the profile, origin, year, valid time or local date, verified
   day count and border count. A marked **Incomplete** file has at least
   one failed day or control. Expand **Review damaged areas** for locations
   and reasons. A failed control alone can leave every day readable.
3. Select a date in the table, then choose north, east, south or west using
   the field buttons. The highlight follows the selected petal. Its 12-bit
   code and tip coordinates appear below. At 4× zoom, scroll with the arrow
   keys inside the tile. The 128 × 128 canvas always holds the original
   pixels. Sorting a column changes only the view.
4. Download CSV for checked dates in calendar order or JSON for those rows
   with evidence. The filename is generated from the checked schema, year
   and completeness. Use **Clear** to discard the session. **Cancel**
   terminates an in-progress read. **Open another** replaces the active
   session when a new file is chosen, even when that file fails to decode.

Weather exports use signed tenths of °C. The display divides by ten.
Factory counts and minutes use direct integers. An empty CSV field or
JSON null represents a checked missing source measurement. Zero remains
numeric. An erasure or failed local check withholds that whole date
from the exported rows. The table still shows the gap. CSV is disabled
if no rows pass. JSON retains diagnostic evidence even in that case.

**Anyone with a decoder can read the exported artwork.** The origin
label and local checks provide no authentication. The browser uses
the source identifiers in the header to select the attribution. See
[weather credits and changes](../data/README.md).

## Reader and evidence contract

- [PNG parser](../web/src/png.ts) checks the 32 MiB limit, signature,
  13-byte IHDR, 5120 × 1920 dimensions (9,830,400 pixels), RGB8 and
  allowed methods before reading the full input. It checks chunk lengths,
  order and CRCs. It accepts only IHDR, IDAT and IEND. It feeds 4 KiB
  slices into the browser's zlib decompressor, limiting output to
  29,491,200 RGB bytes plus 1,920 filter bytes or 3,600 for Adam7.
  It reverses PNG filters directly into a 39,321,600-byte RGBA buffer.
  These sizes describe individual buffers. Peak memory was not measured.
- [Worker](../web/src/worker.ts) and [pixel reader](../web/src/reader.ts)
  operate on original bytes at native resolution. They sample the
  [published anchors](FORMAT.md#pixel-map), reject unreadable headers,
  invalid markers and unknown schemas, and verify each local CRC and
  bound. A failed day or border is isolated. The [geometry](../web/src/geometry.ts)
  has no DOM, sample, storage, network or encoder dependency.
- [Session controller](../web/src/main.ts) passes a nameless blob to one
  disposable worker. The pixel buffer transfers to the inspector. The
  worker terminates after the result or on cancellation. Replacement
  aborts earlier work, releases the buffer and object URLs, and removes
  the old rows, units, inspector and downloads. **Run SQL** starts a
  separate in-memory database worker on demand. The first run loads its
  script and Wasm from the local build. Cancel, reset or replacement
  terminates this worker. There is no service worker, persistent store
  or automatic sample lookup.
  Imported text never becomes markup. CSV tokens are fixed column names,
  derived dates, checked integers and blanks.
- The [typed table](../web/src/table.ts) includes the Python reader's
  [report fields](FORMAT.md#reader-output). Join `rows` and `evidence`
  on the ISO date. The 372 `tiles` carry one-based month and day,
  zero-based pixel centres, ordered petal tips and raw codes when readable.
  Each `state` records direct, padding, erased or the rejection reason.
  A date-like key on a padding tile is only a position label. A raw code
  on an invalid tile is diagnostic and cannot supply a reading.
- Each of 43 `borders` gives its group, centre and check state. Unreadable
  blocks supply no constraints. A checked conflict with an intact group
  retains its disputed pairs in `issues`. The four `grids` preserve
  the [portable grid contract](CORE.md#portable-cases-and-distribution),
  including `padding`, `erased` and `damaged`. As in the Python adapter,
  a disputed pair is a consistency constraint over its intact group.
  A reinforced report also carries month weights. The disposable
  worker runs the [numeric solver](../web/src/solve.ts) on these grids.
  Raw exports keep the original observation states. See the
  [recovery lab](RECOVERY.md#layout-2-recovery-lab) for the two synthetic
  samples, loss controls and evidence download.

## Cross-language test

Start with the [locked Python setup](../README.md#reproducible-setup),
the cached npm dependencies above and a local Chromium executable.
The harness uses Playwright Core and does not download a browser.
Set `CHROMIUM` to its path if needed and `PYTHON` to the environment's
interpreter if it is not the active `python`. From `web/` run

```sh
SEED=731003 npm --offline run cross
```

Omit `SEED` to draw a fresh seed. The command type-checks and builds,
runs [Node tests](../web/test/reader.test.mjs) and starts the
[cross-language harness](../web/test/cross.mjs). The [Python parent-side
helper](../tools/phase03.py) draws separate calendars from different
seeds and two fixed test calendars. It rebuilds PNGs from RGB arrays
and assigns randomized filenames with deliberately wrong profiles and
years. It checks clean reference reads against independently grouped
source rows. All generated inputs and comparison files stay in a temporary
directory outside the build.

The runner serves only built assets at a [mocked subpath](../web/test/browser.mjs)
through Playwright interception. Each comparison uses a fresh context.
After the page and fonts load, the context goes offline. Only the PNG
enters the file picker. After closing that context the runner checks
both downloads, every report property, the adapter grids and the
native January 1 tile bytes. It also compares [language-neutral vectors](../tests/vectors/visible/reader.json)
from the [published examples](FORMAT.md#layout-2-reference-vectors).
The sample test is separate and permits one intercepted PNG per explicit
selection. No external service is required. The [saved run](phase-03.json)
records counts and the replay seed. See [verification](STATUS.md#phase-03-browser-decoder)
for the tested environment and limitations.
