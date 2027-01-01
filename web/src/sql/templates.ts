import {
  base,
  controlsFor,
  groupKey,
  withhold,
  type Panel,
  type Selection,
  type Row,
  type Answer,
} from './model.ts'
import { contradiction, forGroups, four, marginSQL, trace, type Margin } from './proof.ts'
import { maxRows, type Database } from './database.ts'

export const common = {
  reading: 'Daily reading',
  sum: 'SUM · total',
  count: 'COUNT · non-null',
  avg: 'AVG · mean',
  max: 'MAX · highest reading',
  min: 'MIN · lowest reading',
}
export const rectangle = {
  mean: 'Four holes · mean',
  bounds: 'Four holes · tight cell ranges',
  threshold: 'Four holes · any ≥ 34 °C?',
}
export const factory = {
  rate: 'Monthly reject rate',
  dayRate: 'Daily reject rate',
  shift: 'Night shift reject rate',
}
const weatherExplore = {
  misses: 'Five largest forecast misses',
  metrics: 'MAE, RMSE and bias by month and lead',
  hot: 'Consecutive hot days',
  wins: '7 days beats 1 day',
  coverage: 'Complete-case coverage',
}
export const explore = (weather: boolean): Record<string, string> => ({
  details: 'Daily details',
  ...(weather ? weatherExplore : { exceptions: 'Days above 5% rejects' }),
})

const complete =
  'forecast_24h IS NOT NULL AND forecast_72h IS NOT NULL AND forecast_168h IS NOT NULL AND reference IS NOT NULL'
const links = `string_agg(CAST(date_key AS VARCHAR), ',' ORDER BY date_key)`
const metrics = `WITH errors AS (
  SELECT date_key, month(date_key) AS m, lead_hours,
         CASE WHEN common_valid THEN CAST(10 * (forecast - reference) AS INTEGER) END AS err
  FROM horizons
)
SELECT m, lead_hours, COUNT(err) AS pairs,
       SUM(abs(err)) AS abs_tenths, SUM(err * err) AS square_tenths, SUM(err) AS signed_tenths,
       ROUND(AVG(abs(err)) / 10, 4) AS mae_c,
       ROUND(SQRT(AVG(err * err)) / 10, 4) AS rmse_c,
       ROUND(AVG(err) / 10, 4) AS bias_c,
       CASE WHEN COUNT(err) = 0 THEN 'No common dates' END AS unavailable,
       ${links} FILTER (WHERE err IS NOT NULL) AS contributing
FROM errors GROUP BY m, lead_hours ORDER BY m, lead_hours`
const hot = `WITH hot AS (
  SELECT date_key, reference, date_key - CAST(row_number() OVER (ORDER BY date_key) AS INTEGER) AS island
  FROM available_daily WHERE reference >= 34
)
SELECT MIN(date_key) AS start_date, MAX(date_key) AS end_date, COUNT(*) AS days,
       MAX(reference) AS peak_c, ${links} AS contributing
FROM hot GROUP BY island HAVING COUNT(*) >= 2 ORDER BY start_date`

function cohort(filter: string) {
  return `WITH dates AS (
  SELECT date_key, MAX(amount) FILTER (WHERE field='units_inspected') AS inspected,
         MAX(amount) FILTER (WHERE field='units_rejected') AS rejected,
         bool_or(status='unresolved') AS missing
  FROM evidence WHERE field IN ('units_inspected','units_rejected') AND ${filter}
  GROUP BY date_key
), pairs AS (
  SELECT *, inspected IS NOT NULL AND rejected IS NOT NULL AS eligible FROM dates
)
SELECT COUNT(*) AS dates, COUNT(*) FILTER (WHERE missing) AS unknown_dates,
       COUNT(*) FILTER (WHERE eligible) AS paired,
       CASE WHEN NOT bool_or(missing) THEN SUM(rejected) FILTER (WHERE eligible) END AS rejects,
       CASE WHEN NOT bool_or(missing) THEN SUM(inspected) FILTER (WHERE eligible) END AS inspected,
       ${links} FILTER (WHERE eligible) AS contributing
FROM pairs`
}

// Only closed schema names and calendar coordinates derived by the reader enter templates.
export function statement(p: Panel, s: Selection) {
  const { id, index, day, axis } = s
  const onDate = `month(date_key)=${day.month} AND day(date_key)=${day.day}`
  const inGroup = `${axis}(date_key)=${day[axis]}`
  const field = `field='${p.names[index]}'`
  switch (id) {
    case 'reading':
      return `SELECT date_key, field, amount, status, source_null, observed, x, y
FROM evidence WHERE ${field} AND ${onDate}`
    case 'sum':
    case 'count':
    case 'avg':
    case 'max':
    case 'min':
      return `SELECT COUNT(*) AS dates, COUNT(amount) AS present, COUNT(*) FILTER (WHERE status='unresolved') AS missing,
       CASE WHEN NOT bool_or(status='unresolved') THEN SUM(amount) END AS total,
       CASE WHEN NOT bool_or(status='unresolved') THEN ${id}(amount) END AS statistic,
       ${links} FILTER (WHERE amount IS NOT NULL) AS contributing
FROM evidence WHERE ${field} AND ${inGroup}`
    case 'mean':
    case 'bounds':
    case 'threshold':
      return marginSQL
    case 'rate':
    case 'dayRate':
      return cohort(id === 'rate' ? `month(date_key)=${day.month}` : onDate)
    case 'shift':
      return 'SELECT DISTINCT field FROM evidence ORDER BY field'
    case 'details':
      return 'SELECT * FROM available_daily ORDER BY date_key'
    case 'metrics':
      return metrics
    case 'misses':
      return `SELECT date_key, lead_hours, forecast, reference, abs(forecast-reference) AS miss_c
FROM horizons WHERE common_valid
ORDER BY miss_c DESC, date_key, lead_hours LIMIT 5`
    case 'hot':
      return hot
    case 'wins':
      return `SELECT date_key, forecast_24h, forecast_168h, reference,
       abs(forecast_24h-reference) AS miss_24h_c, abs(forecast_168h-reference) AS miss_168h_c
FROM available_daily WHERE ${complete}
  AND abs(forecast_168h-reference) < abs(forecast_24h-reference)
ORDER BY date_key`
    case 'coverage':
      return `SELECT COUNT(*) AS available_dates, COUNT(*) FILTER (WHERE ${complete}) AS complete_dates,
       ${links} FILTER (WHERE ${complete}) AS contributing
FROM available_daily`
    case 'exceptions':
      return `SELECT date_key, units_rejected, units_inspected,
       ROUND(100.0 * units_rejected / units_inspected,4) AS rate_pct
FROM available_daily WHERE month(date_key)=${day.month}
  AND units_inspected > 0 AND 100 * units_rejected > 5 * units_inspected
ORDER BY date_key`
    case 'custom':
      return 'SELECT * FROM available_daily ORDER BY date_key LIMIT 20'
    default:
      throw Error('Unknown preset.')
  }
}

function reading(p: Panel, { index, day }: Selection, row: Row, margins: Margin[]) {
  const field = p.names[index],
    unit = p.table.header.fields[index].unit
  const a = base(
    p,
    [day],
    [index],
    day.date + ' · ' + field,
    unit,
    'Read the selected checked field or its unique recovery.',
  )
  const f = p.fields[index][p.days.indexOf(day)]
  a.arithmetic = f.trace.map(
    ([axis, n, ...res]) =>
      `Round ${f.step} · ${groupKey(axis, n)} · residual (sum, count${res.length === 4 ? ', weighted sum, weighted count' : ''}) = (${res.join(', ')})`,
  )
  if (f.step === 1) {
    const groups = f.trace.map(([axis, n]) => groupKey(axis, n))
    a.arithmetic.unshift(...forGroups(margins, groups, field).map(trace))
  }
  if (row.status === 'unresolved') return withhold(a, f.reason)
  if (row.source_null)
    return {
      ...a,
      result: 'source_null',
      denominator: 0,
      reason: 'Source null. No measurement was recorded.',
    }
  const raw = Number(row.amount)
  a.arithmetic.push(p.weather ? raw + ' tenths ÷ 10 = ' + raw / 10 + ' °C' : raw + ' ' + unit)
  return { ...a, result: raw / (p.weather ? 10 : 1), numerator: raw, denominator: 1 }
}

function aggregate(p: Panel, s: Selection, row: Row, margins: Margin[]) {
  const { id, axis, index, day } = s,
    key = groupKey(axis, day[axis])
  const days = p.days.filter((t) => t[axis] === day[axis])
  const a = base(
    p,
    days,
    [index],
    key + ' · ' + p.names[index],
    id === 'count' ? 'readings' : p.table.header.fields[index].unit,
    'One group. Sum and count the known non-null values including zeros.',
  )
  const [border] = forGroups(margins, [key], p.names[index])
  const useBorder = border && ['sum', 'count', 'avg'].includes(id)
  if (useBorder) {
    a.status = 'VERIFIED'
    a.method = 'Use the checked group once. The other axis constrains the same dates.'
    a.evidence.groups = [key]
    a.arithmetic = [trace(border)]
  } else if (row.missing)
    return withhold(a, 'Unresolved values might change this statistic. A visible subset cannot certify it.')
  const total = useBorder ? border.total : Number(row.total)
  const count = useBorder ? border.n : Number(row.present)
  a.denominator = count
  a.coverage.eligible = count
  if (id === 'count') return { ...a, result: count, numerator: count }
  if (!count) return withhold(a, 'All readings are source nulls. No non-null contributions.')
  const scale = p.weather ? 10 : 1
  const amount = id === 'avg' || id === 'sum' ? total : Number(row.statistic)
  a.numerator = amount
  a.result = amount / (id === 'avg' ? count : 1) / scale
  a.arithmetic ??= []
  a.arithmetic.push(
    `${amount}${id === 'avg' ? ' ÷ ' + count : ''}${p.weather ? ' ÷ 10' : ''} = ${a.result} ${a.unit}`,
  )
  if (!useBorder) a.evidence.contributing = dates(row)
  return a
}

function rate(p: Panel, { id, day }: Selection, row: Row, margins: Margin[]) {
  const month = id === 'rate',
    key = 'month/' + day.month
  const days = month ? p.days.filter((t) => t.month === day.month) : [day]
  const a = base(
    p,
    days,
    [1, 2],
    (month ? key : day.date) + ' · matched inspections',
    '% rejected',
    'Pair dates first. Divide total rejected by total inspected over those same dates, then multiply by 100.',
  )
  a.assumptions.push(
    'Daily counts refer to the same cohort. Include zero counts. Exclude pairs with a source null. A positive denominator is required.',
  )
  if (id === 'shift')
    return withhold(a, 'The panel has daily totals only. No shift field is encoded.', 'UNSUPPORTED')
  const [i] = forGroups(margins, [key], p.names[1]),
    [r] = forGroups(margins, [key], p.names[2])
  if (
    month &&
    i?.n === days.length &&
    r?.n === days.length &&
    (row.unknown_dates || a.coverage.recovered)
  ) {
    a.method = 'Both checked counts equal the calendar length. Every date belongs to both totals.'
    a.coverage.eligible = days.length
    a.evidence.groups = [key]
    a.arithmetic = [trace(i), trace(r)]
    a.status = 'VERIFIED'
    a.numerator = r.total
    a.denominator = i.total
  } else {
    if (row.unknown_dates)
      return withhold(
        a,
        month
          ? 'Lost overlap evidence. Marginal counts cannot identify the same eligible dates.'
          : 'No unique count pair for this date.',
      )
    a.coverage.eligible = Number(row.paired)
    a.evidence.contributing = dates(row)
    if (!row.paired) return withhold(a, 'No eligible pairs. A source null excludes the date.')
    a.numerator = Number(row.rejects)
    a.denominator = Number(row.inspected)
  }
  if (a.numerator > a.denominator) return withhold(a, 'Rejections exceed inspections.', 'INVALID')
  if (a.denominator === 0) return withhold(a, 'Zero inspections. The rate is undefined.')
  a.result = (100 * a.numerator) / a.denominator
  a.arithmetic ??= []
  a.arithmetic.push(`${a.numerator} ÷ ${a.denominator} × 100 = ${a.result.toFixed(4)}%`)
  return a
}

export function dates(row: Row) {
  return row.contributing ? String(row.contributing).split(',') : row.date_key ? [String(row.date_key)] : []
}

function available(p: Panel, { id, day }: Selection, rows: Row[]) {
  const days = p.days.filter(
    (t, j) =>
      (id !== 'exceptions' || t.month === day.month) &&
      p.fields.every((col) => ['recovered', 'direct'].includes(col[j].state)),
  )
  const scale = p.weather ? '°C' : 'units and minutes'
  const definitions: Record<string, [string, string]> = {
    details: [scale, 'Read dated complete tiles, including checked source nulls.'],
    coverage: ['dates', 'Count dates with all three leads and reference present.'],
    metrics: [
      '°C',
      'Common dates by month and lead. Divide absolute and signed totals by 10 × pairs. RMSE is √(sum of squared tenths ÷ pairs) ÷ 10.',
    ],
    hot: [
      'days and °C',
      'Runs of at least two consecutive dates with reference ≥ 34 °C. Gaps and nulls break runs.',
    ],
    wins: ['°C', 'Compare absolute errors over common dates. Only strict improvements count.'],
    misses: ['°C', 'Rank absolute errors across all leads on common dates. Break ties by date then lead.'],
    exceptions: [
      '% rejected',
      'For this month, review dates above 5% rejected among pairs with positive inspections. A monthly ratio can conceal a daily spike.',
    ],
  }
  const [unit, method] = definitions[id]
  const a = base(
    p,
    days,
    [0, 1, 2, 3],
    'Available rows only · ' + (id === 'exceptions' ? 'month/' + day.month : p.table.header.year),
    unit,
    method,
  )
  a.coverage.excluded =
    (id === 'exceptions' ? p.days.filter((t) => t.month === day.month).length : p.days.length) - days.length
  a.coverage.returned = rows.length
  if (!days.length) return withhold(a, 'No available dates in scope.')
  if (id === 'coverage') {
    a.numerator = Number(rows[0].complete_dates)
    a.denominator = Number(rows[0].available_dates)
  } else if (['metrics', 'wins', 'misses'].includes(id)) {
    a.coverage.eligible = days.length - a.coverage.source_null
    if (!a.coverage.eligible) return withhold(a, 'No common dates. A source null prevents comparison.')
  } else if (id === 'exceptions') {
    a.coverage.eligible = days.filter((t) => {
      const j = p.days.indexOf(t)
      return Number(p.fields[1][j].value) > 0 && p.fields[2][j].source_null === false
    }).length
    if (!a.coverage.eligible) return withhold(a, 'No eligible dates with positive inspections.')
  }
  a.evidence.contributing = [...new Set(rows.flatMap(dates))]
  return { ...a, result: rows }
}

export async function execute(db: Database, p: Panel, s: Selection, text: string): Promise<Answer> {
  const { id, index } = s
  const margins = (await db.query(marginSQL)) as Margin[]
  const conflict = contradiction(p, margins)
  if (conflict) return conflict
  if (id === 'custom') {
    const a = base(
      p,
      p.days,
      [],
      'Custom projection · unlinked',
      'user-defined',
      'No proof or date lineage is assigned to custom SQL.',
    )
    const blocked = withhold(
      a,
      'Custom results are exploratory. No evidence status for this projection.',
      'UNSUPPORTED',
    )
    blocked.coverage = {
      calendar: p.days.length,
      available: p.available,
      direct: p.direct,
      recovered: p.available - p.direct,
    }
    blocked.evidence.dates = []
    if (p.available !== p.days.length)
      return { ...blocked, reason: 'Resolve all missing readings before editing SQL.' }
    const rows = await db.custom(text, p.weather)
    return { ...blocked, result: rows.slice(0, maxRows), truncated: rows.length > maxRows }
  }
  // Rebuild templates from the selection. The editor cannot modify a certified statement.
  const rows = id in rectangle ? margins : await db.query(statement(p, s))
  let a: Answer
  if (id in rectangle)
    a = four(
      p,
      index,
      p.days.filter((t) => t.state === 'erased'),
      id,
      rows,
    )
  else if (id === 'reading') a = reading(p, s, rows[0], margins)
  else if (id in common) a = aggregate(p, s, rows[0], margins)
  else if (id in factory) a = rate(p, s, rows[0], margins)
  else a = available(p, s, rows)
  return a.evidence.groups.length ? a : controlsFor(p, a)
}
