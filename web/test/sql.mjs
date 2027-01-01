// Only static build assets and one PNG at a time reach Chromium. Expected results
// and source tables stay in this parent test and are read after the browsers close.
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs'
import { execFileSync } from 'node:child_process'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { launch, open } from './browser.mjs'

const work = mkdtempSync(join(tmpdir(), 'zari-sql-'))
const art = '../artwork/',
  lab = art + 'day04/',
  phase = art + 'phase02/'
const answers = {},
  extras = {},
  report = { coldContexts: 0, engineAssets: 0, unexpectedRequests: 0, queries: 0 }
const stamp = (m, d = 1) => `2025-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`
const browser = await launch()
let page, context, requests, errors
async function session(width = 1360) {
  ;({ page, context, requests, errors } = await open(browser, { sql: true, width }))
  assert.equal(await page.evaluate(() => navigator.onLine), false)
  report.coldContexts++
}
async function close() {
  assert.deepEqual(errors, [])
  assert.equal(requests.length, 2)
  assert.ok(requests.some((u) => u.endsWith('.wasm')))
  assert.ok(requests.some((u) => u.endsWith('.js')))
  report.engineAssets += requests.length
  await context.close()
}
async function input(path) {
  console.log('Reading', typeof path === 'string' ? path.split('/').at(-1) : path.name)
  await page.locator('#file').setInputFiles(path)
  await page.locator('#sql>summary').click()
  await page.waitForFunction(() => document.querySelector('#queryState').textContent.includes('first run'))
  assert.equal(page.workers().length, 0)
  assert.ok(await page.locator('#saveSQL').isDisabled())
}
async function download(id) {
  const event = page.waitForEvent('download')
  await page.locator('#' + id).press('Enter')
  return readFileSync(await (await event).path())
}
async function run(id, date, value, blocked = false) {
  await page.selectOption('#preset', id)
  if (date) await page.fill('#sqlDate', date)
  if (value) await page.fill('#statement', value)
  await page.locator('#runSQL').press('Enter')
  await page.waitForFunction(() => !document.querySelector('#runSQL').disabled, null, { timeout: 55000 })
  const state = await page.locator('#queryState').innerText()
  if (blocked) {
    assert.match(state, /Query unavailable/, value)
    assert.ok(await page.locator('#saveSQL').isDisabled())
    return
  }
  assert.ok(await page.locator('#saveSQL').isEnabled(), id + ' ' + state + ' ' + errors.join())
  const { engine, answer, tiles, groups } = JSON.parse(await download('saveSQL'))
  assert.equal(engine, 'v1.4.3')
  report.engine = engine
  report.queries++
  for (const name of ['unit', 'method', 'scope', 'assumptions', 'coverage', 'evidence', 'status'])
    assert.ok(answer[name], name)
  for (const name of ['result', 'numerator', 'denominator']) assert.ok(Object.hasOwn(answer, name))
  if (answer.status !== 'UNSUPPORTED') assert.ok(tiles.length || groups.length)
  if (['UNKNOWN', 'INVALID'].includes(answer.status)) assert.equal(answer.result, null)
  if (id === 'custom') {
    assert.equal(answer.status, 'UNSUPPORTED')
    assert.deepEqual(tiles, [])
    assert.ok(await page.locator('#lineage').isHidden())
  }
  return answer
}
async function pilot() {
  await input(lab + 'surat-2025-july.png')
  assert.deepEqual(requests, [])
  answers.direct = await run('reading', stamp(1))
  answers.null = await run('reading', stamp(1, 9))
  answers.recovered = await run('reading', stamp(7, 10))
  assert.match(await page.innerText('#sourceProof'), /1344, 1024.*recovered 32.4.*column\/10.*324, 1/)
  assert.deepEqual(answers.recovered.evidence.groups, ['day/10'])
  assert.equal((await run('custom', null, 'SELECT COUNT(*) AS n FROM daily')).result[0].n, 334)
  assert.equal((await run('custom', null, 'SELECT COUNT(*) AS n FROM recovered')).result[0].n, 31)
  assert.equal((await run('custom', null, 'SELECT COUNT(*) AS n FROM available_daily')).result[0].n, 365)
  await page.fill('#target', stamp(1, 9))
  await page.click('#one')
  await page.locator('#sql:not([open])>summary').click()
  const recoveredNull = await run('reading', stamp(1, 9))
  assert.deepEqual(
    [recoveredNull.status, recoveredNull.result, recoveredNull.denominator],
    ['RECOVERED', 'source_null', 0],
  )
  await input(lab + 'four-a.png')
  assert.ok(await page.locator('#preset option[value=custom]').isDisabled())
  for (const key of ['mean', 'bounds', 'threshold']) answers[key] = await run(key)
  assert.equal(answers.mean.numerator, 1280)
  assert.equal(answers.mean.arithmetic.filter((v) => v.endsWith('(640, 2)')).length, 4)
  assert.deepEqual(answers.threshold.illustrations.map((v) => v.celsius).sort(), [
    '30, 34, 34, 30',
    '32, 32, 32, 32',
  ])
  assert.equal(answers.bounds.tight, true)
  assert.equal(answers.bounds.feasible, 1361)
  assert.deepEqual(Object.values(answers.bounds.ranges), Array(4).fill([-36, 100]))
  assert.deepEqual(
    answers.threshold.illustrations.map((r) => r.completions).sort((a, b) => a - b),
    [39, 1322],
  )
  assert.equal((await run('sum', stamp(6))).result, 982.4)
  assert.equal((await run('count', stamp(6))).result, 30)
  const avg = await run('avg', stamp(6))
  assert.deepEqual([avg.status, avg.numerator, avg.denominator], ['VERIFIED', 9824, 30])
  assert.equal((await run('max', stamp(6))).status, 'UNKNOWN')
  assert.equal((await run('min', stamp(6))).status, 'UNKNOWN')
  await page.selectOption('#sqlAxis', 'day')
  assert.equal((await run('sum', stamp(6, 10))).result, 376)
  const partial = await run('coverage')
  assert.equal(partial.coverage.excluded, 4)
  assert.equal(partial.denominator, 361)
  assert.match(partial.scope, /Available rows only/)
  await input(join(work, 'conflict.png'))
  answers.contradiction = await run('reading', stamp(7, 10))
  for (const n of [324, 335])
    assert.ok(answers.contradiction.arithmetic.some((s) => s.includes('(' + n + ', 1)')))
  assert.equal((await run('details')).status, 'INVALID')
  await input(join(work, 'masked.png'))
  answers.masked_month = await run('rate', stamp(7))
  answers.masked_day = await run('dayRate', stamp(7, 10))
  answers.shift = await run('shift', stamp(7, 10))
  assert.equal(answers.masked_month.coverage.unresolved, 2)
  assert.deepEqual(answers.masked_month.evidence.groups, ['month/7'])
  await input(join(work, 'lost.png'))
  answers.lost_controls = await run('rate', stamp(7))
  await input(art + 'factory-2025.png')
  answers.intact_month = await run('rate', stamp(7))
  answers.zero = await run('dayRate', stamp(1, 5))
  answers.null_inspected = await run('rate', stamp(3))
  answers.null_rejected = await run('rate', stamp(8))
  await input(join(work, 'overlap.png'))
  const lost = await run('rate', stamp(6))
  assert.equal(lost.status, 'UNKNOWN')
  assert.equal(lost.denominator, null)
  assert.match(lost.reason, /overlap/)
}

async function weather() {
  await input(phase + 'surat-2025.png')
  for (const id of ['details', 'coverage', 'misses', 'hot', 'wins', 'metrics']) extras[id] = await run(id)
  await page.locator('#results tbody button').first().click()
  assert.equal(await page.locator('#geoDay option').count(), 31)
  await page.locator('#locate').click()
  assert.match(await page.innerText('#date'), /Jan 1, 2025/)
  await page.evaluate(() => {
    document.querySelector('#runSQL').click()
    document.querySelector('#stopSQL').click()
  })
  assert.match(await page.innerText('#queryState'), /cancelled/)
  assert.ok(await page.locator('#saveSQL').isDisabled())
  assert.equal(
    (
      await run(
        'custom',
        null,
        'SELECT month(date_key) AS m, AVG(reference) AS temperature FROM daily GROUP BY m ORDER BY m',
      )
    ).result.length,
    12,
  )
  await page.click('#resetSQL')
  assert.ok(await page.locator('#sqlOutput').isHidden())
  const fake = await run('custom', null, "SELECT '<b>display</b>' AS date_key FROM daily LIMIT 1")
  assert.equal(fake.result[0].date_key, '<b>display</b>')
  assert.equal(await page.locator('#results b').count(), 0)
  assert.equal((await run('custom', null, 'SELECT * FROM horizons')).truncated, true)
  await run('custom', null, 'SELECT ' + Array(25).fill('date_key').join(',') + ' FROM daily', true)
  await run(
    'custom',
    null,
    'SELECT ' +
      Array(10)
        .fill("'" + 'a'.repeat(79) + "'")
        .join(',') +
      ' FROM daily',
    true,
  )
  const rejected = [
    'SELECT * FROM daily; SELECT * FROM daily',
    'DELETE FROM daily',
    "COPY daily TO 'no.csv'",
    'INSTALL json',
    'SET threads=2',
    "SELECT * FROM read_csv('missing.csv')",
    "SELECT * FROM 'https://example.invalid/data.parquet'",
    "SELECT * FROM query('select 1')",
    'SELECT * FROM daily, evidence',
    'SELECT /* comment */ * FROM daily',
    'SELECT ( FROM daily',
    'SELECT * FROM duckdb_settings()',
    'SELECT random() FROM daily',
    'SELECT * FROM daily UNION SELECT * FROM daily',
  ]
  for (const sql of rejected) await run('custom', null, sql, true)
  report.rejected = rejected.length + 2
  await input(join(work, 'ties.png'))
  const ties = await run('misses')
  assert.deepEqual(
    ties.result.map((r) => [r.date_key, r.lead_hours]),
    [
      ['2024-01-01', 24],
      ['2024-01-01', 72],
      ['2024-01-02', 24],
      ['2024-01-02', 72],
      ['2024-01-04', 24],
    ],
  )
  assert.deepEqual(
    (await run('hot')).result.map((r) => r.days),
    [2, 5],
  )
  const metrics = await run('metrics')
  assert.equal(
    metrics.result.filter((r) => r.m === 2 && r.pairs === 0 && r.mae_c === null && r.unavailable).length,
    3,
  )
  const coverage = await run('coverage')
  assert.deepEqual([coverage.numerator, coverage.denominator], [336, 366])
  await input(join(work, 'gaps.png'))
  const streaks = await run('hot')
  assert.deepEqual(
    streaks.result.map((r) => r.days),
    [2, 2],
  )
  assert.equal(streaks.coverage.excluded, 4)
}
async function factory() {
  for (const plant of ['a', 'b']) {
    await input(phase + 'plant-' + plant + '-2025.png')
    extras[plant] = []
    for (let m = 1; m <= 12; m++) extras[plant].push(await run('rate', stamp(m)))
    extras[plant + 'Alerts'] = await run('exceptions', stamp(1))
    assert.equal((await run('dayRate', stamp(3, 15))).reason.includes('source null'), true)
    await page.selectOption('#preset', 'reading')
    await page.selectOption('#sqlField', '2')
    const zero = await run('reading', stamp(2, 1))
    assert.equal(zero.result, 0)
    assert.equal(zero.status, 'VERIFIED')
  }
}
async function reimport() {
  await input('public/lab/reinforced.png')
  await page.click('#four')
  await page.locator('#sql:not([open])>summary').click()
  const before = await run('reading', stamp(6, 10))
  assert.equal(before.status, 'RECOVERED')
  assert.ok(before.evidence.groups.includes('weighted/6'))
  const buffer = await download('png')
  await close()
  await session(390)
  await input({ name: 'copy.png', mimeType: 'image/png', buffer })
  const after = await run('reading', stamp(6, 10))
  assert.deepEqual(after, before)
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth))
  await page.click('#clear')
  assert.equal(await page.locator('#result').innerHTML(), '')
  await close()
}

function csv(name) {
  return readFileSync('../data/' + name + '.csv', 'utf8')
    .trim()
    .split(/\r?\n/)
    .slice(1)
    .map((s) => s.split(','))
    .map(([date, ...v]) => ({ date, v: v.map((x) => (x === '' ? null : Number(x))) }))
}
function check() {
  const reference = JSON.parse(readFileSync('../docs/day-05.json')).answers
  assert.equal(Object.keys(answers).length, 15)
  report.pilot = {}
  for (const [key, v] of Object.entries(reference)) {
    const a = answers[key]
    assert.equal(a.status, v.status, key)
    assert.equal(a.denominator, v.denominator, key)
    if (v.numerator !== undefined) assert.equal(a.numerator, v.numerator, key)
    if (v.numerator !== undefined && v.denominator)
      assert.equal(a.result, (100 * v.numerator) / v.denominator)
    else if (Array.isArray(v.result)) assert.deepEqual(a.result, v.result.map(Number))
    else
      assert.equal(
        a.result,
        v.result === null || v.result === 'source_null' ? v.result : Number(v.result),
        key,
      )
    report.pilot[key] = [a.status, a.result, a.numerator, a.denominator]
  }
  const real = csv('phase01/tables/surat_gfs_era5_2025')
  const common = real.filter((r) => !r.v.includes(null))
  assert.equal(extras.coverage.numerator, common.length)
  assert.equal(extras.coverage.denominator, real.length)
  assert.deepEqual(
    extras.details.result.map((r) => Object.values(r)),
    real.map(({ date, v }) => [date, ...v.map((n) => n / 10)]),
  )
  const misses = common.flatMap(({ date, v }) =>
    [24, 72, 168].map((lead, i) => [date, lead, Math.abs(v[i] - v[3]) / 10]),
  )
  misses.sort((a, b) => b[2] - a[2] || a[0].localeCompare(b[0]) || a[1] - b[1])
  assert.deepEqual(
    extras.misses.result.map((r) => [r.date_key, r.lead_hours, r.miss_c]),
    misses.slice(0, 5),
  )
  assert.deepEqual(
    extras.wins.result.map((r) => r.date_key),
    common.filter(({ v }) => Math.abs(v[2] - v[3]) < Math.abs(v[0] - v[3])).map((r) => r.date),
  )
  const streaks = []
  let run = []
  for (const { date, v } of real) {
    if (v[3] >= 340) run.push(date)
    else {
      if (run.length >= 2) streaks.push(run)
      run = []
    }
  }
  if (run.length >= 2) streaks.push(run)
  assert.deepEqual(
    extras.hot.result.map((r) => r.contributing.split(',')),
    streaks,
  )
  const metrics = extras.metrics.result
  assert.equal(metrics.length, 36)
  for (const row of metrics) {
    const dates = common.filter((r) => Number(r.date.slice(5, 7)) === row.m)
    const errors = dates.map(({ v }) => v[[24, 72, 168].indexOf(row.lead_hours)] - v[3])
    const n = errors.length
    const sum = (f) => errors.reduce((total, x) => total + f(x), 0)
    assert.deepEqual(
      row.contributing.split(','),
      dates.map((r) => r.date),
    )
    assert.deepEqual(
      [row.pairs, row.abs_tenths, row.square_tenths, row.signed_tenths],
      [n, sum(Math.abs), sum((x) => x * x), sum((x) => x)],
    )
    const values = [
      sum(Math.abs) / (10 * n),
      Math.sqrt(sum((x) => x * x) / n) / 10,
      sum((x) => x) / (10 * n),
    ]
    for (const [i, key] of ['mae_c', 'rmse_c', 'bias_c'].entries())
      assert.ok(Math.abs(row[key] - values[i]) <= 0.000050001)
  }
  report.weather = {
    common: common.length,
    metrics: metrics.length,
    streaks: streaks.length,
    wins: extras.wins.result.length,
  }
  for (const plant of ['a', 'b']) {
    const rows = csv('phase01/tables/synthetic_factory_' + plant + '_2025')
    for (const [j, a] of extras[plant].entries()) {
      const pairs = rows.filter(
        ({ date, v }) => Number(date.slice(5, 7)) === j + 1 && v[1] !== null && v[2] !== null,
      )
      const total = (i) => pairs.reduce((s, { v }) => s + v[i], 0)
      assert.deepEqual(
        [a.coverage.eligible, a.numerator, a.denominator],
        [pairs.length, total(2), total(1)],
      )
      assert.equal(a.status, total(1) ? 'VERIFIED' : 'UNKNOWN')
      assert.equal(a.result, total(1) ? (100 * total(2)) / total(1) : null)
    }
  }
  assert.deepEqual(
    extras.aAlerts.result.map((r) => r.date_key),
    [stamp(1)],
  )
  assert.equal(extras.bAlerts.result.length, 0)
  assert.equal(extras.a[0].result, 1)
  assert.equal(extras.b[0].result, 1)
  assert.deepEqual(
    [extras.a[2].coverage.eligible, extras.a[2].numerator, extras.a[2].denominator],
    [29, 344, 34400],
  )
  report.factory = {
    months: 24,
    januaryPercent: 1,
    aboveFivePercent: [extras.aAlerts.result.length, extras.bAlerts.result.length],
  }
}
try {
  report.chromium = browser.version()
  execFileSync(process.env.PYTHON ?? 'python', ['-B', '-m', 'tools.phase05', '--out', work], {
    cwd: '..',
    stdio: 'inherit',
  })
  await session()
  await pilot()
  await weather()
  await factory()
  await reimport()
  check()
  console.log('SQL comparison passed', report)
  if (process.argv[2]) writeFileSync(process.argv[2], JSON.stringify(report, null, 2) + '\n')
} finally {
  await browser.close()
  rmSync(work, { recursive: true, force: true })
}
