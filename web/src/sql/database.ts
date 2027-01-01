import { AsyncDuckDB, VoidLogger, type AsyncDuckDBConnection } from '@duckdb/duckdb-wasm'
import workerURL from '@duckdb/duckdb-wasm/dist/duckdb-browser-eh.worker.js?url'
import wasmURL from '@duckdb/duckdb-wasm/dist/duckdb-eh.wasm?url'
import type { Panel, Row, Scalar } from './model.ts'

export const maxRows = 400
export const timeoutMs = 12000

// Vite emits both files under the configured base. Cache executable bytes only,
// never a database. Blob workers inherit the page CSP, including on static hosts.
async function assets() {
  const [js, wasm] = await Promise.all(
    [workerURL, wasmURL].map(async (path) => {
      if (new URL(path, location.href).origin !== location.origin)
        throw Error('Expected local DuckDB assets.')
      const r = await fetch(path, { credentials: 'omit', redirect: 'error' })
      if (!r.ok) throw Error('Local DuckDB assets unavailable.')
      return r.blob()
    }),
  )
  const binary = URL.createObjectURL(new Blob([wasm], { type: 'application/wasm' }))
  const policy = `{
   const load=self.fetch.bind(self)
   self.fetch=(resource,options)=>{
     if(String(resource.url??resource)!==${JSON.stringify(binary)})throw Error('External requests disabled')
     return load(resource,options)
   }
   self.XMLHttpRequest=self.WebSocket=self.EventSource=self.importScripts=undefined
 }
`
  const worker = URL.createObjectURL(new Blob([policy, js], { type: 'text/javascript' }))
  return { worker, binary }
}
let cached: ReturnType<typeof assets> | undefined

// Bind every value, including dates and observation labels, as data.
async function insert(conn: AsyncDuckDBConnection, name: string, rows: Scalar[][]) {
  const batch = 50
  for (let i = 0; i < rows.length; i += batch) {
    const block = rows.slice(i, i + batch)
    const tuple = '(' + block[0].map(() => '?').join(',') + ')'
    const statement = await conn.prepare(
      'INSERT INTO ' + name + ' VALUES ' + block.map(() => tuple).join(','),
    )
    try {
      await statement.query(...block.flat())
    } finally {
      await statement.close()
    }
  }
}

async function populate(c: AsyncDuckDBConnection, p: Panel) {
  for (const setting of [
    'autoinstall_known_extensions=false',
    'autoload_known_extensions=false',
    'allow_community_extensions=false',
    'enable_external_access=false',
    "memory_limit='64MB'",
    "max_temp_directory_size='0B'",
    'max_expression_depth=100',
    'lock_configuration=true',
  ])
    await c.query('SET ' + setting)
  await c.query(`CREATE TABLE evidence(date_key DATE, field VARCHAR, amount INTEGER, status VARCHAR,
   source_null BOOLEAN, observed VARCHAR, x INTEGER, y INTEGER);
   CREATE TABLE controls(axis VARCHAR, idx INTEGER, field VARCHAR, total INTEGER, n INTEGER, x INTEGER, y INTEGER)`)
  const cells = p.days.flatMap((day, j) =>
    p.names.map((name, i) => {
      const f = p.fields[i][j]
      return [
        day.date,
        name,
        (f.state === 'direct' || f.state === 'recovered') && typeof f.value === 'number' ? f.value : null,
        f.state,
        f.source_null,
        p.table.evidence[day.date][i],
        ...day.center,
      ]
    }),
  )
  await insert(c, 'evidence', cells)
  const borders: Scalar[][] = []
  for (const [axis, blocks] of Object.entries({ ...p.table.controls, weighted: p.table.weighted ?? {} })) {
    for (const [key, pairs] of Object.entries(blocks)) {
      if (p.table.issues.some((issue) => issue.at === axis + '/' + key)) continue
      const idx = Number(key)
      const x = axis === 'day' ? 64 + 128 * idx : axis === 'month' ? 4160 : 5056
      const y = axis === 'day' ? 1792 : 128 + 128 * idx
      pairs.forEach(([sum, n], i) => borders.push([axis, idx, p.names[i], sum, n, x, y]))
    }
  }
  await insert(c, 'controls', borders)
  // Identifiers come exclusively from the two closed schemas in model.ts.
  const cols = p.names
    .map((name) => {
      const expr = `MAX(amount) FILTER (WHERE field='${name}')`
      return (p.weather ? `CAST(${expr} * 0.1 AS DECIMAL(5,1))` : expr) + ' AS ' + name
    })
    .join(',\n')
  await c.query(`CREATE VIEW daily AS SELECT date_key, ${cols} FROM evidence
   GROUP BY date_key HAVING bool_and(status='direct');
   CREATE VIEW recovered AS SELECT date_key, ${cols} FROM evidence
   GROUP BY date_key HAVING bool_and(status IN ('direct','recovered')) AND bool_or(status='recovered');
   CREATE VIEW available_daily AS SELECT * FROM daily UNION ALL SELECT * FROM recovered;
   CREATE VIEW margins AS
     SELECT b.axis,b.idx,b.field,b.total,b.n,
       COALESCE(SUM(e.amount) FILTER (WHERE e.status='direct'),0)::INTEGER AS visible,
       COUNT(e.amount) FILTER (WHERE e.status='direct') AS present,
       COUNT(*) FILTER (WHERE e.status!='direct') AS gaps
     FROM controls b JOIN evidence e ON b.field=e.field AND
       ((b.axis='month' AND b.idx=month(e.date_key)) OR (b.axis='day' AND b.idx=day(e.date_key)))
     GROUP BY b.axis,b.idx,b.field,b.total,b.n`)
  if (p.weather) {
    const arms = [24, 72, 168].map(
      (lead, i) => `SELECT date_key, ${lead} AS lead_hours, ${p.names[i]} AS forecast,
      reference, ${p.names.map((n) => n + ' IS NOT NULL').join(' AND ')} AS common_valid FROM available_daily`,
    )
    await c.query('CREATE VIEW horizons AS ' + arms.join(' UNION ALL '))
  }
}

// Deliberately small editable dialect. DuckDB tokenizes it and then parses and
// binds the complete derived table in prepare(). Never execute the input as a script.
const functions = new Set(
  'min max avg sum count abs round sqrt floor ceil coalesce nullif month day year'.split(' '),
)
const keywords = new Set(
  'select distinct as from where and or not in between is null true false group by having order asc desc nulls first last limit offset case when then else end'.split(
    ' ',
  ),
)
export async function validate(db: AsyncDuckDB, source: string, weather: boolean) {
  const text = source.trim().replace(/;$/, '').trim()
  const fail = () => {
    throw Error(
      'Use one simple SELECT from a listed view. No scripts, joins, comments, files or external functions.',
    )
  }
  if (!text || text.length > 4096 || /[^\x20-\x7E\n\t\r]/.test(text)) fail()
  const { offsets, types } = await db.tokenize(text)
  const words = offsets.map((n, i) =>
    text
      .slice(n, offsets[i + 1])
      .trim()
      .toLowerCase(),
  )
  const from = words.indexOf('from')
  const relations = [
    'daily',
    'available_daily',
    'recovered',
    'controls',
    'evidence',
    ...(weather ? ['horizons'] : []),
  ]
  if (
    offsets[0] !== 0 ||
    words.length > 512 ||
    words[0] !== 'select' ||
    from < 2 ||
    !relations.includes(words[from + 1]) ||
    ![undefined, 'where', 'group', 'order', 'limit', 'offset', 'having'].includes(words[from + 2])
  )
    fail()
  let depth = 0
  for (const [i, w] of words.entries()) {
    if ((w === 'select' && i !== 0) || (w === 'from' && (i !== from || depth))) fail()
    if (w === '(') depth++
    if (w === ')') depth--
    if (depth < 0 || depth > 20) fail()
    if (types[i] === 1 && /^\d{1,9}(\.\d{1,9})?$/.test(w)) continue
    if (types[i] === 2 && /^'[^']{0,80}'$/.test(w)) continue
    if (types[i] === 3 && /^(\(|\)|,|\+|-|\*|\/|%|=|<>|!=|<=?|>=?)$/.test(w)) continue
    if (![0, 4].includes(types[i]) || !/^[a-z][a-z0-9_]{0,63}$/.test(w)) fail()
    if (types[i] === 4 && !keywords.has(w) && !functions.has(w)) fail()
    if (words[i + 1] === '(' && !functions.has(w) && !keywords.has(w)) fail()
  }
  if (depth) fail()
  return `SELECT * FROM (\n${text}\n) AS local_result LIMIT ${maxRows + 1}`
}

function rows(table: Awaited<ReturnType<AsyncDuckDBConnection['query']>>): Row[] {
  if (table.numRows > maxRows + 1 || table.numCols > 24)
    throw Error('Result exceeds the row or 24-column limit.')
  const out: Row[] = []
  for (let i = 0; i < table.numRows; i++) {
    const row: Row = Object.create(null)
    for (const [j, f] of table.schema.fields.entries()) {
      let value = table.getChildAt(j)!.get(i)
      if (value !== null && f.type.toString().startsWith('Date'))
        value = new Date(Number(value)).toISOString().slice(0, 10)
      if (value !== null && 'scale' in f.type && f.type.toString().startsWith('Decimal')) {
        const raw = Number(value.toString())
        if (!Number.isSafeInteger(raw)) throw Error('Decimal exceeds the exact display range.')
        value = raw / 10 ** Number(f.type.scale)
      }
      if (typeof value === 'bigint')
        value = Number.isSafeInteger(Number(value)) ? Number(value) : String(value)
      if (value !== null && !['string', 'number', 'boolean'].includes(typeof value))
        throw Error('Only scalar results are supported.')
      if (typeof value === 'number' && !Number.isFinite(value))
        throw Error('Non-finite result. Check the denominator.')
      if (String(value).length > 4096) throw Error('Result cell too large.')
      row[f.name] = value
    }
    out.push(row)
  }
  if (new TextEncoder().encode(JSON.stringify(out)).length > 262144) throw Error('Result exceeds 256 KiB.')
  return out
}

export class Database {
  private db?: AsyncDuckDB
  private conn?: AsyncDuckDBConnection
  private disposed = false
  version = ''
  async start(p: Panel) {
    cached ??= assets().catch((e) => {
      cached = undefined
      throw e
    })
    const { worker, binary } = await cached
    if (this.disposed) throw Error('Cancelled')
    const db = (this.db = new AsyncDuckDB(new VoidLogger(), new Worker(worker)))
    await db.instantiate(binary)
    await db.open({
      maximumThreads: 1,
      allowUnsignedExtensions: false,
      query: { castDecimalToDouble: false },
      opfs: { fileHandling: 'manual' },
    })
    this.version = await db.getVersion()
    this.conn = await db.connect()
    await populate(this.conn, p)
  }
  async query(sql: string) {
    return rows(await this.conn!.query(sql))
  }
  async custom(text: string, weather: boolean) {
    const safe = await validate(this.db!, text, weather)
    const prepared = await this.conn!.prepare(safe)
    try {
      return rows(await prepared.query())
    } finally {
      await prepared.close()
    }
  }
  dispose() {
    this.disposed = true
    void this.db?.terminate()
    this.conn = undefined
    this.db = undefined
  }
}
