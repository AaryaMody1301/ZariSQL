import { $, download } from './view.ts'
import { readPNG, writePNG } from './png.ts'
import { toGrids } from './table.ts'
import type { Table, Tile } from './table.ts'
import { damage, randomDays, type Step } from './damage.ts'
import type { Finding } from './solve.ts'

export type History = {
  original: Blob
  steps: Step[]
  applied: boolean
  target?: string
  seed?: string
  sample?: boolean
}
const scope =
  'One visible panel. Assume checked records and totals are accurate and damage is accidental. Rows are months, columns are days. Failed readings stay unavailable. Only forced deductions are recovered. A stalled solver alone leaves the answer unknown.'
const rectangle = (t: Tile) => [6, 7].includes(t.month) && [10, 11].includes(t.day)

function witness(table: Table, field: Finding[]) {
  if (table.header.series !== 'synthetic-weather' || table.weighted || table.issues.length !== 4) return ''
  const holes = field.filter((f) => f.value === 'erased')
  if (
    holes.length !== 4 ||
    !holes.every(
      (f) =>
        [6, 7].includes(f.row) &&
        [10, 11].includes(f.column) &&
        f.state === 'unresolved' &&
        f.trace.length === 2 &&
        f.trace.every(([, , s, n]) => s === 640 && n === 2),
    )
  )
    return ''
  return 'Ambiguous 24 h forecast · Each affected row and column needs two readings totalling 64 °C. June [30, 34] and July [34, 30] fit. Two rows of [32, 32] also fit. Did any reach 34 °C? Yes in the first case, no in the second.'
}

function fieldName(table: Table, index: number) {
  return (
    table.header.profile === 'manufacturing'
      ? ['Produced', 'Inspected', 'Rejected', 'Downtime']
      : ['24 h', '72 h', '168 h', 'Reference']
  )[index]
}

function aggregate(table: Table, field: Finding[], month: number) {
  const group = field.filter((f) => f.row === month)
  const label = fieldName(table, 0) + ' · month ' + month
  if (field.some((f) => f.state === 'inconsistent')) return label + ' · Inconsistent'
  const pair = table.controls.month[month]?.[0]
  if (!pair && group.some((f) => f.state === 'unresolved'))
    return label + ' · Unknown without a checked total or complete readings'
  const known = group.map((f) => f.value).filter((v) => typeof v === 'number')
  const [s, n] = pair ?? [known.reduce((a, b) => a + b, 0), known.length]
  return `${label} · Exact sum ${s} ${table.header.profile === 'manufacturing' ? 'units' : 'tenths of °C'} · ${n} non-null · ${pair ? 'checked month border' : 'complete readings'}`
}

// Each trace cites the group as it stood before that simultaneous round.
function support(fields: Finding[][]) {
  return fields.map((field) =>
    field
      .filter((f) => f.state === 'recovered')
      .map((f) => ({
        point: [f.row, f.column],
        from: f.trace.map(([axis, n]) => ({
          control: [axis, n],
          records: field
            .filter((g) => g[axis] === n && g.step < f.step && ['direct', 'recovered'].includes(g.state))
            .map((g) => [g.row, g.column]),
        })),
      })),
  )
}

export function lab(
  table: Table,
  currentCopy: Blob,
  pixels: Uint8ClampedArray,
  fields: Finding[][],
  signal: AbortSignal,
  history: History,
  open: (b: Blob, h: History) => void,
  select: (t: Tile) => void,
) {
  const button = (id: string) => $<HTMLButtonElement>('#' + id)
  const days = table.tiles.filter((t) => t.state !== 'padding')
  const target = $<HTMLInputElement>('#target'),
    seed = $<HTMLInputElement>('#seed')
  const { steps, original, applied } = history
  const active = applied ? steps : []
  const all = fields.flat()
  const count = (state: string) => all.filter((f) => f.state === state).length
  const ambiguity = count('inconsistent') ? '' : witness(table, fields[0])
  const erased = days.filter((t) => t.state === 'erased')
  const wholeMonth =
    erased.length >= 28 &&
    erased.every((t) => t.month === erased[0].month) &&
    days.filter((t) => t.month === erased[0].month).length === erased.length
  const fromColumns =
    wholeMonth &&
    fields.every((field) =>
      field
        .filter((f) => f.row === erased[0].month)
        .every((f) => f.state === 'recovered' && f.trace.some((t) => t[0] === 'column')),
    )
  const weightedRectangle =
    table.weighted && erased.length === 4 && erased.every(rectangle) && count('recovered') === 16
  $('#outcome').textContent =
    ['direct', 'recovered', 'unresolved', 'inconsistent'].map((s) => count(s) + ' ' + s).join(' · ') +
    ' fields'
  $('#scope').textContent = scope
  $('#witness').textContent =
    ambiguity ||
    (fromColumns
      ? 'Each day-of-month column lost just one reading per field. Subtracting the surviving counts and sums restores the entire month.'
      : weightedRectangle
        ? 'Day weights separate the two unknowns in a month. Ordinary and weighted counts distinguish a source null from zero.'
        : '')
  $('#history').textContent = 'On this copy · ' + (active.map((s) => s.label).join(' → ') || 'No edits')
  target.min = days[0].date
  target.max = days.at(-1)!.date
  target.value =
    history.target ??
    days.find((t) => t.state !== 'direct')?.date ??
    days.find((t) => t.month === 7 && t.day === 10)!.date
  seed.value = history.seed ?? '42'
  button('resetLab').disabled = !applied
  button('replay').disabled = !steps.length
  button('breakW').hidden = !table.weighted
  button('random').disabled = days.filter((t) => t.state === 'direct').length < 12

  function display(t: Tile) {
    target.value = t.date
    const items = fields.map((field) => field[days.indexOf(t)])
    $('#values').textContent =
      t.date +
      ' · ' +
      items
        .map((f, i) => {
          const info = table.header.fields[i]
          const value = f.source_null
            ? 'source null'
            : typeof f.value === 'number' && f.state !== 'inconsistent'
              ? f.value / 10 ** info.scale + ' ' + info.unit
              : ''
          const state = f.value === 'damaged' && f.state === 'unresolved' ? 'unavailable' : f.state
          return fieldName(table, i) + ' · ' + state + (value ? ' ' + value : '')
        })
        .join('  |  ')
    $('#logic').textContent =
      items[0].trace
        .map(
          ([axis, n, ...residual]) =>
            `${axis} ${n} residual (sum, count${residual.length === 4 ? ', weighted sum, weighted count' : ''}) = ${residual.join(', ')}`,
        )
        .join(' · ') ||
      items[0].reason ||
      'Direct fields come from checked day tiles.'
    $('#aggregate').textContent = aggregate(table, fields[0], t.month)
    button('flip').disabled = t.state !== 'direct'
  }
  const selected = () => days.find((t) => t.date === target.value)!
  display(selected())
  if (history.target || (history.sample && table.header.series === 'synthetic-weather')) select(selected())
  target.onchange = () => {
    if (selected()) select(selected())
  }
  button('proof').onclick = () => {
    if (!target.reportValidity() || !selected()) return
    const evidence = {
      scope,
      header: table.header,
      issues: table.issues,
      observed: table.evidence,
      grids: toGrids(table),
      weighted: table.weighted,
      fields,
      support: support(fields),
      ambiguity,
      aggregate: aggregate(table, fields[0], selected().month),
      edits: active,
    }
    download(JSON.stringify(evidence), 'recovery.json', 'application/json', signal)
  }
  button('png').onclick = () => download(currentCopy, 'panel-copy.png', 'image/png', signal)

  async function run(id: string) {
    if (!target.reportValidity() || !selected()) return
    const t = selected()
    const next = { ...history, target: t.date, seed: seed.value }
    if (id === 'resetLab') return open(original, { ...next, applied: false })
    if (id === 'random' && (!seed.reportValidity() || !seed.value)) return
    if (id !== 'replay') {
      let step: Step
      const [x, y] = t.center
      if (id === 'breakMonth') step = { label: 'Month ' + t.month, centers: [[4160, y]] }
      else if (id === 'breakDay') step = { label: 'Day border ' + t.day, centers: [[x, 1792]] }
      else if (id === 'breakW') step = { label: 'W1 ' + t.month, centers: [[5056, y]] }
      else {
        const chosen =
          id === 'month'
            ? days.filter((d) => d.month === t.month)
            : id === 'four'
              ? days.filter(rectangle)
              : id === 'random'
                ? randomDays(days, seed.valueAsNumber)
                : [t]
        if (id === 'random' || id === 'four') next.target = chosen[0].date
        step = {
          label: id + ' ' + (id === 'random' ? 'seed ' + seed.value : next.target),
          centers: chosen.map((d) => d.center),
          flip: id === 'flip',
        }
      }
      next.steps = [...active, step]
    }
    for (const b of document.querySelectorAll<HTMLButtonElement>('#result .lab button')) b.disabled = true
    try {
      const source = id === 'replay' ? await readPNG(original) : pixels
      if (signal.aborted) return
      const modified = damage(source, id === 'replay' ? next.steps : next.steps.slice(-1))
      const output = await writePNG(modified)
      if (!signal.aborted) open(output, { ...next, applied: true })
    } catch {
      if (!signal.aborted)
        $('#outcome').textContent =
          'Unable to encode this copy. Open the original again in a browser with compression support.'
    }
  }
  for (const id of [
    'one',
    'month',
    'four',
    'random',
    'flip',
    'breakMonth',
    'breakDay',
    'breakW',
    'resetLab',
    'replay',
  ])
    button(id).onclick = () => run(id)
  return display
}
