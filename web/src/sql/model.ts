import type { Finding } from '../solve.ts'
import type { Table, Tile } from '../table.ts'

export type Scalar = string | number | boolean | null
export type Row = Record<string, Scalar>
export type Panel = ReturnType<typeof panel>
export function panel(table: Table, fields: Finding[][]) {
  const weather = table.header.profile === 'surat_weather'
  const names = weather
    ? ['forecast_24h', 'forecast_72h', 'forecast_168h', 'reference']
    : ['units_produced', 'units_inspected', 'units_rejected', 'downtime_minutes']
  const days = table.tiles.filter((t) => t.state !== 'padding')
  const states = days.map((_, j) => fields.map((col) => col[j].state))
  const direct = states.filter((row) => row.every((s) => s === 'direct')).length
  const available = states.filter((row) => row.every((s) => s === 'direct' || s === 'recovered')).length
  const conflict = fields.flat().find((f) => f.state === 'inconsistent')
  return { weather, names, days, fields, table, direct, available, conflict }
}

export type Status = 'VERIFIED' | 'RECOVERED' | 'BOUNDED' | 'UNKNOWN' | 'INVALID' | 'UNSUPPORTED'
export type Answer = {
  status: Status
  result: Scalar | Row[] | number[]
  scope: string
  method: string
  unit: string
  coverage: Record<string, number>
  numerator: number | null
  denominator: number | null
  assumptions: string[]
  reason?: string
  evidence: { dates: string[]; contributing?: string[]; groups: string[]; fields: string[] }
  arithmetic?: string[]
  illustrations?: Row[]
  tight?: boolean
  feasible?: number
  ranges?: Record<string, number[]>
  truncated?: boolean
}
export type Selection = { id: string; day: Tile; index: number; axis: 'month' | 'day' }

// Keys are explicit on the query plan. Never infer lineage from text in result cells.
export function base(
  p: Panel,
  days: Tile[],
  indices: number[],
  scope: string,
  unit: string,
  method: string,
): Answer {
  const coverage = {
    calendar: p.days.length,
    dates: days.length,
    direct: 0,
    recovered: 0,
    unresolved: 0,
    inconsistent: 0,
    source_null: 0,
  }
  for (const t of days) {
    const row = indices.map((i) => p.fields[i][p.days.indexOf(t)])
    if (row.some((f) => f.state === 'inconsistent')) coverage.inconsistent++
    else if (row.some((f) => f.state === 'unresolved')) coverage.unresolved++
    else if (row.some((f) => f.state === 'recovered')) coverage.recovered++
    else coverage.direct++
    if (row.some((f) => f.source_null)) coverage.source_null++
  }
  return {
    status: coverage.recovered ? 'RECOVERED' : 'VERIFIED',
    result: null,
    scope,
    unit,
    method,
    coverage,
    numerator: null,
    denominator: null,
    assumptions: [
      'One upright panel with trustworthy checked data and accidental loss. Source nulls are distinct from unreadable fields.',
    ],
    evidence: { dates: days.map((t) => t.date), groups: [], fields: indices.map((i) => p.names[i]) },
  }
}

export function withhold(a: Answer, reason: string, status: Status = 'UNKNOWN'): Answer {
  return { ...a, status, result: null, reason }
}

export function groupKey(axis: string, n: number) {
  return (axis === 'row' ? 'month' : axis === 'column' ? 'day' : axis) + '/' + n
}

export function controlsFor(p: Panel, a: Answer) {
  const keys = new Set(a.evidence.groups)
  const dates = new Set(a.evidence.dates)
  for (const field of a.evidence.fields) {
    const findings = p.fields[p.names.indexOf(field)]
    for (const [j, t] of p.days.entries())
      if (dates.has(t.date)) {
        for (const [axis, n] of findings[j].controls) {
          keys.add(groupKey(axis, n))
          if (axis === 'row' && p.table.weighted?.[n]) keys.add('weighted/' + n)
        }
      }
  }
  a.evidence.groups = [...keys]
  return a
}
