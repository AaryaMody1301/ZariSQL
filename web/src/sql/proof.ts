import { bounds, type Tile } from '../table.ts'
import { base, groupKey, withhold, type Answer, type Panel, type Row } from './model.ts'

// In row order every solution has the form (x, top-x, left-x, bottom-left+x).
// The columns constrain the same four cells. Never add them to the row totals.
export function interval([top, bottom, left, right]: number[], low: number, high: number) {
  if (top + bottom !== left + right) throw Error('Row and column residuals disagree.')
  const start = Math.max(low, top - high, left - high, low - bottom + left)
  const end = Math.min(high, top - low, left - low, high - bottom + left)
  if (start > end) throw Error('No completion fits the field limits.')
  return [start, end]
}

export function enumerate(totals: number[], low: number, high: number, threshold: number) {
  const [start, end] = interval(totals, low, high)
  const [top, bottom, left, right] = totals
  const examples = new Map<boolean, { count: number; values: number[]; spread: number }>()
  const ranges = Array.from({ length: 4 }, () => [high, low])
  for (let a = low; a <= high; a++) {
    const b = top - a,
      c = left - a,
      d = right - b
    const values = [a, b, c, d]
    const valid = c + d === bottom && values.every((v) => v >= low && v <= high)
    if (valid !== (a >= start && a <= end)) throw Error('Enumeration disagrees with the interval.')
    if (!valid) continue
    for (const [i, v] of values.entries()) {
      ranges[i][0] = Math.min(ranges[i][0], v)
      ranges[i][1] = Math.max(ranges[i][1], v)
    }
    const reached = Math.max(...values) >= threshold
    const spread = Math.max(...values) - Math.min(...values),
      old = examples.get(reached)
    if (!old) examples.set(reached, { count: 1, values, spread })
    else {
      old.count++
      if (spread < old.spread) {
        old.spread = spread
        old.values = values
      }
    }
  }
  return { ranges, examples, feasible: end - start + 1 }
}

// Apply the Python pilot's joint capacity test. Nonnegative differences between
// successive counts, including both end caps, must partition each cell's capacity.
export function ordered(margins: number[][]) {
  let previous = Array(4).fill(8188),
    low = 0,
    high = 0
  for (const current of [...margins, [0, 0, 0, 0]]) {
    const [a, b] = interval(
      previous.map((v, i) => v - current[i]),
      0,
      4094,
    )
    low += a
    high += b
    previous = current
  }
  if (low > 4094 || high < 4094) throw Error('No jointly ordered factory completion.')
}

export const marginSQL = `SELECT axis, idx, field, total, n, visible, present, gaps,
       total - visible AS residual, n - present AS numeric_left
FROM margins ORDER BY axis, idx, field`

export type Margin = {
  axis: string
  idx: number
  field: string
  total: number
  n: number
  visible: number
  present: number
  gaps: number
  residual: number
  numeric_left: number
}
export function trace(g: Margin) {
  return `${g.axis}/${g.idx} · ${g.field} · (sum, count) (${g.total}, ${g.n}) − direct (${g.visible}, ${g.present}) = (${g.residual}, ${g.numeric_left})`
}

export function axes(block: Tile[]) {
  const months = [...new Set(block.map((t) => t.month))]
  const days = [...new Set(block.map((t) => t.day))]
  if (block.length !== 4 || months.length !== 2 || days.length !== 2) return []
  return [...months.map((n) => 'month/' + n), ...days.map((n) => 'day/' + n)]
}

export function forGroups(margins: Margin[], keys: string[], name: string) {
  return keys.flatMap((k) => margins.filter((g) => g.field === name && groupKey(g.axis, g.idx) === k))
}

export function contradiction(p: Panel, margins: Margin[]): Answer | undefined {
  function invalid(reason: string, groups: string[], tiles: Tile[], arithmetic: string[]) {
    const a = base(
      p,
      tiles,
      [0, 1, 2, 3],
      'Entire panel',
      'unavailable',
      'Contradiction check before answering',
    )
    a.evidence.groups = groups
    a.arithmetic = arithmetic
    return withhold(a, reason, 'INVALID')
  }
  if (p.conflict) {
    const f = p.conflict
    // The solver identifies the row even when only its W1 packet survived.
    const groups = f.controls.flatMap(([axis, n]) => {
      const key = groupKey(axis, n)
      if (axis !== 'row' || !p.table.weighted?.[n]) return [key]
      const weight = 'weighted/' + n
      return p.table.controls.month[n] ? [key, weight] : [weight]
    })
    const field = p.names[p.fields.findIndex((col) => col.includes(f))]
    const reasons = forGroups(margins, groups, field).map(trace)
    for (const i of p.table.issues)
      if (i.code.endsWith('mismatch')) {
        if (!groups.includes(i.at)) groups.push(i.at)
        reasons.push(i.at + ' · ' + i.detail)
      }
    return invalid(
      f.reason,
      groups,
      p.days.filter((t) => t.month === f.row && t.day === f.column),
      reasons,
    )
  }
  if (!p.weather) {
    for (const key of new Set(margins.map((g) => groupKey(g.axis, g.idx)))) {
      const groups = p.names
        .slice(0, 3)
        .flatMap((name) => forGroups(margins, [key], name))
        .filter((g) => g.gaps === g.numeric_left)
      if (groups.some((g, i) => i > 0 && g.residual > groups[i - 1].residual))
        return invalid(
          'Outstanding counts violate produced ≥ inspected ≥ rejected.',
          [key],
          [],
          groups.map(trace),
        )
    }
  }
  const missing = p.days.filter((_, j) => p.fields[0][j].state === 'unresolved')
  const keys = axes(missing)
  if (!keys.length) return
  const counts: number[][] = []
  try {
    for (const [i, name] of p.names.entries()) {
      const groups = forGroups(margins, keys, name)
      if (groups.length !== 4 || groups.some((g) => g.numeric_left !== 2 || g.gaps !== 2)) continue
      const totals = groups.map((g) => g.residual)
      interval(totals, ...bounds(p.table.header.profile, i))
      if (!p.weather && i < 3) counts.push(totals)
    }
    if (counts.length > 1) ordered(counts)
  } catch (e) {
    return invalid(
      (e as Error).message,
      keys,
      missing,
      margins.filter((g) => keys.includes(groupKey(g.axis, g.idx))).map(trace),
    )
  }
}

export function four(p: Panel, index: number, block: Tile[], id: string, rows: Row[]): Answer {
  const keys = axes(block),
    groups = forGroups(rows as Margin[], keys, p.names[index])
  const a = base(
    p,
    block,
    [index],
    p.names[index] + ' · four erased days',
    id === 'threshold' ? 'boolean' : '°C',
    'Subtract direct readings on both axes. Add disjoint months once. Intersect all four integer domains, then enumerate every possible first cell.',
  )
  a.evidence.groups = groups.map((g) => groupKey(g.axis, g.idx))
  a.arithmetic = groups.map(trace)
  a.assumptions.push(
    'Only the four selected erasures in these groups. Integer tenths of °C from −1000 to 1000. No climate prior.',
  )
  if (!keys.length || block.some((t) => t.state !== 'erased') || a.coverage.unresolved !== 4)
    return withhold(
      a,
      'Requires four unresolved erasures in two months and two day columns.',
      'UNSUPPORTED',
    )
  if (groups.length !== 4 || groups.some((g) => g.gaps !== 2 || g.numeric_left !== 2))
    return withhold(a, 'Both margins must establish four numeric contributions.')
  const totals = groups.map((g) => g.residual)
  const { ranges, examples, feasible } = enumerate(totals, -1000, 1000, 340)
  a.feasible = feasible
  a.coverage.eligible = 4
  a.arithmetic.push(
    `${feasible} of 2001 first-cell values fit. Counts of completions are not probabilities.`,
  )
  if (id === 'mean')
    return {
      ...a,
      status: 'VERIFIED',
      result: (totals[0] + totals[1]) / 40,
      numerator: totals[0] + totals[1],
      denominator: 4,
      method:
        'Add the two disjoint monthly residuals in tenths. Divide by four, then by ten to display °C.',
    }
  if (id === 'bounds') {
    a.ranges = Object.fromEntries(block.map((t, i) => [t.date, ranges[i].map((v) => v / 10)]))
    const range = a.ranges[block[0].date]
    return {
      ...a,
      scope: a.scope + ' · first cell ' + block[0].date,
      tight: true,
      denominator: 1,
      status: feasible === 1 ? 'RECOVERED' : 'BOUNDED',
      result: feasible === 1 ? range[0] : range,
    }
  }
  a.illustrations = [...examples].map(([reached, e]) => ({
    reached,
    completions: e.count,
    celsius: e.values.map((v) => v / 10).join(', '),
  }))
  a.scope += ' · any ≥ 34 °C?'
  a.denominator = 4
  return examples.size > 1
    ? withhold(a, 'Valid completions disagree. Illustrations are possibilities only.')
    : { ...a, status: 'RECOVERED', result: examples.has(true) }
}
