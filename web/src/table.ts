export type Profile = 'surat_weather' | 'manufacturing'
export type Field = { name: string; unit: string; scale: number }
export type Header = {
  profile: Profile
  version: 1 | 2
  year: number
  origin: string
  fields: Field[]
  protection: 'basic' | 'reinforced'
  bits: 12
  series?: string
  location?: string
  sources?: string[]
  columns?: string[]
  latitude_e2?: number | null
  longitude_e2?: number | null
  valid_minute_utc?: number | null
}
export type Value = number | null
export type Pair = [sum: number, count: number]
export type Point = [x: number, y: number]
export type Axis = 'month' | 'day'
export type Fault = 'invalid_symbol' | 'bad_check' | 'invalid_value' | 'erased'
export type State = 'value' | 'source_null' | Fault
export type ControlFault =
  | 'invalid_symbol'
  | 'bad_check'
  | 'invalid_control'
  | 'control_mismatch'
  | 'weighted_mismatch'
export type Issue = { at: string; code: Fault | ControlFault; detail: string; pairs?: Pair[] }
export type Tile = {
  date: string
  month: number
  day: number
  center: Point
  tips: Point[]
  state: 'direct' | 'padding' | Fault
  codes?: number[]
}
export type Border = { axis: Axis; index: number; center: Point; state: 'checked' | ControlFault }
export type Table = {
  status: 'ok' | 'damaged'
  header: Header
  rows: Record<string, Value[]>
  evidence: Record<string, State[]>
  controls: Record<Axis, Record<number, Pair[]>>
  weighted?: Record<number, Pair[]>
  tiles: Tile[]
  borders: Border[]
  issues: Issue[]
}

export function bounds(profile: Profile, i: number): [minimum: number, maximum: number] {
  return profile === 'surat_weather' ? [-1000, 1000] : [0, i === 3 ? 1440 : 4094]
}

type Cell = Value | 'damaged' | 'erased' | 'padding'
export type Grid = {
  domain: { name: string; minimum: number; maximum: number; scale: number }
  version: 'basic' | 'W1'
  weighted?: Grid['controls']
  cells: [number, number, Cell][]
  controls: ['row' | 'column', number, number, number][]
}

// zarisql-grid-v1 coordinates. As in the calendar adapter, a checked dispute
// enters only as a consistency constraint over an entirely visible group.
// Unreadable controls are absent. Their locations/reasons stay in Table.
export function toGrids(table: Table): Grid[] {
  return table.header.fields.map(({ name, scale }, i) => {
    const [minimum, maximum] = bounds(table.header.profile, i)
    const grid: Grid = {
      domain: { name, minimum, maximum, scale },
      version: table.weighted ? 'W1' : 'basic',
      ...(table.weighted && { weighted: [] }),
      cells: [],
      controls: [],
    }
    for (const t of table.tiles) {
      const cell =
        t.state === 'direct'
          ? table.rows[t.date][i]
          : t.state === 'padding' || t.state === 'erased'
            ? t.state
            : 'damaged'
      grid.cells.push([t.month, t.day, cell])
    }
    for (const { axis, index, state } of table.borders) {
      const pairs =
        state === 'control_mismatch'
          ? table.issues.find((issue) => issue.at === `${axis}/${index}`)?.pairs
          : table.controls[axis][index]
      if (pairs) grid.controls.push([axis === 'month' ? 'row' : 'column', index, ...pairs[i]])
    }
    for (const [key, pairs] of Object.entries(table.weighted ?? {})) {
      if (grid.controls.some(([a, m]) => a === 'row' && m === Number(key)))
        grid.weighted!.push(['row', Number(key), ...pairs[i]])
    }
    return grid
  })
}

export function csv(table: Table) {
  // Every token comes from a closed schema, a derived ISO date or a checked integer.
  const columns = table.header.columns ?? ['date', ...table.header.fields.map((f) => f.name)]
  const lines = Object.entries(table.rows).map(([day, values]) => [day, ...values].join(','))
  return [columns.join(','), ...lines].join('\n') + '\n'
}
