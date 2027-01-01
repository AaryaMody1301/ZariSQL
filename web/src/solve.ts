// Numeric evidence only. No file, rendering, storage or calendar dependencies.
import type { Grid, Pair, Value } from './table.ts'

type Axis = 'row' | 'column'
type Key = [Axis, number]
type Cell = Grid['cells'][number]
type Trace = [Axis, number, number, number, ...number[]]
export type Finding = {
  row: number
  column: number
  state: 'direct' | 'recovered' | 'unresolved' | 'inconsistent'
  value: Cell[2]
  source_null: boolean | null
  step: number
  controls: Key[]
  trace: Trace[]
  reason: string
}
const id = (k: Key) => k.join('/')
const order = (a: Key, b: Key) => (a[0] === b[0] ? a[1] - b[1] : a[0] === 'column' ? -1 : 1)
const axes = ([r, c]: Cell): Key[] => [
  ['row', r],
  ['column', c],
]
const position = (key: Key, cell: Cell) => cell[key[0] === 'row' ? 1 : 0]
const unique = (keys: Key[]) => [...new Map(keys.map((k) => [id(k), k])).values()].sort(order)
const gap = (c: Cell) => c[2] === 'erased' || c[2] === 'damaged'
const integer = (n: number) => {
  if (!Number.isSafeInteger(n)) throw Error('unsafe arithmetic')
  return n
}

function infer(t: Trace, positions: number[], lo: number, hi: number): Value[] {
  const [, , sum, count, moment, valid] = t
  if (count < 0 || count > positions.length || sum < integer(lo * count) || sum > integer(hi * count))
    throw Error('impossible residual sum or count')
  if (moment !== undefined) {
    if (positions.length === 2) {
      const [i, j] = positions
      function split(s: number, w: number) {
        const n = integer(w - integer(i * s))
        if (n % (j - i)) throw Error('non-integral weighted solution')
        const b = n / (j - i)
        return [integer(s - b), b]
      }
      const values = split(sum, moment),
        flags = split(count, valid)
      return values.map((v, k) => {
        if (flags[k] === 0 && v === 0) return null
        if (flags[k] === 1 && v >= lo && v <= hi) return v
        throw Error('inconsistent weighted sum or validity')
      })
    }
    const add = (a: number, b: number) => integer(a + b)
    if (
      valid < positions.slice(0, count).reduce(add, 0) ||
      valid > positions.slice(positions.length - count).reduce(add, 0)
    )
      throw Error('impossible weighted validity')
    if (count > 1 && count < positions.length && positions.length <= 31 && positions.at(-1)! <= 31) {
      const possible = Array<bigint>(count + 1).fill(0n)
      possible[0] = 1n
      for (const p of positions) for (let k = count; k > 0; k--) possible[k] |= possible[k - 1] << BigInt(p)
      if (!(possible[count] & (1n << BigInt(valid)))) throw Error('impossible weighted validity')
    }
    if (count === 1 && (!positions.includes(valid) || moment !== integer(valid * sum)))
      throw Error('impossible weighted singleton')
    for (const b of [lo, hi]) {
      const diff = integer(sum - integer(b * count)),
        wd = integer(moment - integer(b * valid))
      const a = integer((positions[0] ?? 0) * diff),
        z = integer((positions.at(-1) ?? 0) * diff)
      if (wd < Math.min(a, z) || wd > Math.max(a, z)) throw Error('impossible weighted sum')
    }
  }
  return positions.length === 1 ? [count === 1 ? sum : null] : []
}

function finding(
  c: Cell,
  state: Finding['state'],
  value: Cell[2],
  controls: Key[] = [],
  trace: Trace[] = [],
  reason = '',
  step = 0,
): Finding {
  return {
    row: c[0],
    column: c[1],
    state,
    value,
    source_null: state === 'direct' || state === 'recovered' ? value === null : null,
    controls,
    trace,
    reason,
    step,
  }
}

export function solve(grid: Grid): Finding[] {
  const { minimum: lo, maximum: hi, scale } = grid.domain
  if (
    typeof grid.domain.name !== 'string' ||
    !grid.domain.name.trim() ||
    !Number.isSafeInteger(lo) ||
    !Number.isSafeInteger(hi) ||
    lo > hi ||
    !Number.isSafeInteger(scale) ||
    scale < 0 ||
    !['basic', 'W1'].includes(grid.version)
  )
    throw Error('invalid domain or version')
  const cells = [...grid.cells].sort((a, b) => a[0] - b[0] || a[1] - b[1])
  const groups = new Map<string, Cell[]>(),
    known = new Map<Cell, Finding>()
  const real: Cell[] = []
  for (const [i, c] of cells.entries()) {
    const [r, d, v] = c
    if (
      c.length !== 3 ||
      ![r, d].every((n) => Number.isSafeInteger(n) && n >= 0) ||
      (i && cells[i - 1][0] === r && cells[i - 1][1] === d)
    )
      throw Error('invalid or duplicate point')
    if (v === 'padding') continue
    if (!gap(c)) {
      if (v !== null && (typeof v !== 'number' || !Number.isSafeInteger(v) || v < lo || v > hi))
        throw Error('invalid direct value')
      known.set(c, finding(c, 'direct', v))
    }
    real.push(c)
    for (const k of axes(c)) {
      const key = id(k)
      if (!groups.has(key)) groups.set(key, [])
      groups.get(key)!.push(c)
    }
  }
  const ordinary = new Map<string, Pair>(),
    weighted = new Map<string, Pair>(),
    keys: Key[] = []
  for (const [target, entries] of [
    [ordinary, grid.controls],
    [weighted, grid.weighted ?? []],
  ] as const) {
    for (const entry of entries) {
      const [a, n, s, c] = entry,
        k: Key = [a, n],
        name = id(k)
      if (entry.length !== 4 || !Number.isSafeInteger(n) || !groups.has(name) || target.has(name))
        throw Error('invalid control')
      if (target === weighted && (grid.version !== 'W1' || !ordinary.has(name))) throw Error('unpaired W1')
      target.set(name, [s, c])
      if (target === ordinary) keys.push(k)
    }
  }
  keys.sort(order)
  for (let step = 1; ; step++) {
    const proposals = new Map<Cell, Finding>(),
      traces = new Map<string, Trace>()
    const pending = new Map<string, Cell[]>(),
      deps = new Map<string, Key[]>()
    function conflict(support: Key[], reason: string) {
      const controls = unique(support)
      for (const f of known.values()) for (const t of f.trace) traces.set(id([t[0], t[1]]), t)
      const trace = controls.flatMap((k) => (traces.has(id(k)) ? [traces.get(id(k))!] : []))
      const affected = new Set(
        controls.flatMap((k) => (groups.get(id(k))!.some(gap) ? [] : groups.get(id(k))!)),
      )
      return real.map((c) =>
        gap(c) || affected.has(c)
          ? finding(c, 'inconsistent', c[2], controls, trace, reason)
          : known.get(c)!,
      )
    }
    for (const k of keys) {
      const name = id(k),
        w = weighted.get(name)
      let [sum, count] = ordinary.get(name)!,
        [moment, valid] = w ?? [0, 0]
      if (![sum, count].every(Number.isSafeInteger)) return conflict([k], 'non-integer control')
      if (![moment, valid].every(Number.isSafeInteger)) return conflict([k], 'non-integer weighted control')
      const missing: Cell[] = [],
        parents = [k]
      for (const c of groups.get(name)!) {
        const f = known.get(c)
        if (!f) {
          missing.push(c)
          continue
        }
        parents.push(...f.controls)
        if (typeof f.value === 'number') {
          sum = integer(sum - f.value)
          count--
          if (w) {
            const weight = position(k, c)
            moment = integer(moment - integer(weight * f.value))
            valid = integer(valid - weight)
          }
        }
      }
      const t: Trace = [...k, sum, count, ...(w ? [moment, valid] : [])]
      traces.set(name, t)
      const support = unique(parents)
      let values
      try {
        values = infer(
          t,
          missing.map((c) => position(k, c)),
          lo,
          hi,
        )
      } catch (e) {
        return conflict(support, (e as Error).message)
      }
      if (missing.length) {
        pending.set(name, missing)
        deps.set(name, support)
      }
      if (missing.some((c) => c[2] === 'damaged')) continue
      for (const [i, value] of values.entries()) {
        const c = missing[i],
          old = proposals.get(c)
        const proof = unique([...support, ...(old?.controls ?? [])])
        if (old && old.value !== value) return conflict(proof, 'row and column deductions disagree')
        proposals.set(c, finding(c, 'recovered', value, proof, [...(old?.trace ?? []), t], '', step))
      }
    }
    if (proposals.size) {
      for (const [c, f] of proposals) known.set(c, f)
      continue
    }
    // A closed component needs equal residual mass and count on the two axes.
    const unseen = new Set(real.filter((c) => !known.has(c)))
    for (const start of unseen) {
      const stack = [start],
        component = new Set<string>()
      while (stack.length) {
        const c = stack.pop()!
        if (!unseen.delete(c)) continue
        for (const k of axes(c)) {
          const name = id(k)
          if (!component.has(name)) {
            component.add(name)
            stack.push(...(pending.get(name) ?? []))
          }
        }
      }
      const names = [...component]
      if (
        names.every((n) => traces.has(n)) &&
        [2, 3].some(
          (i) =>
            names.reduce(
              (s, n) => integer(s + (n.startsWith('row') ? 1 : -1) * Number(traces.get(n)![i])),
              0,
            ) !== 0,
        )
      )
        return conflict(
          names.flatMap((n) => deps.get(n)!),
          'row and column residual totals disagree',
        )
    }
    return real.map((c) => {
      const available = axes(c).filter((k) => traces.has(id(k)))
      return (
        known.get(c) ??
        finding(
          c,
          'unresolved',
          c[2],
          available,
          available.map((k) => traces.get(id(k))!),
          c[2] === 'damaged' ? 'damaged evidence' : 'no singleton control',
        )
      )
    })
  }
}

export function solveFields(grids: Grid[], factory: boolean, weights: Record<number, Pair[]> = {}) {
  const fields = grids.map(solve)
  for (const [key, pairs] of Object.entries(weights)) {
    const month = Number(key)
    for (const [i, field] of fields.entries()) {
      if (grids[i].controls.some(([axis, n]) => axis === 'row' && n === month)) continue
      // A surviving moment without its ordinary partner is a veto only.
      let [total, valid] = pairs[i],
        possible = 1n
      for (const f of field) {
        if (f.row !== month) continue
        if (f.state !== 'direct' && f.state !== 'recovered') possible |= possible << BigInt(f.column)
        else if (typeof f.value === 'number') {
          total -= f.column * f.value
          valid -= f.column
        }
      }
      const { minimum, maximum } = grids[i].domain
      if (
        valid < 0 ||
        valid > 496 ||
        !(possible & (1n << BigInt(valid))) ||
        total < minimum * valid ||
        total > maximum * valid
      ) {
        for (const [j, f] of field.entries())
          if (f.row === month || f.step || typeof f.value === 'string') {
            field[j] = finding(
              [f.row, f.column, f.step ? 'erased' : f.value],
              'inconsistent',
              f.step ? 'erased' : f.value,
              [['row', month]],
              [],
              'unpaired weighted control disagrees',
            )
          }
      }
    }
  }
  if (factory) {
    for (const [i, f] of fields[0].entries()) {
      const values = fields
        .slice(0, 3)
        .map((field) => (field[i].state === 'inconsistent' ? null : field[i].value))
        .filter((v) => typeof v === 'number')
      if (values.some((v, j) => j > 0 && v > values[j - 1])) {
        for (const field of fields)
          for (const item of field)
            if (item.step || (item.row === f.row && item.column === f.column)) {
              if (item.step) item.value = 'erased'
              item.source_null = null
              item.state = 'inconsistent'
              item.reason = 'factory invariant violated by proposed repair'
            }
        break
      }
    }
  }
  return fields
}
