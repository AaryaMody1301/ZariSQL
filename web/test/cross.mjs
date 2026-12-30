// Browser boundary: only a PNG enters the file chooser. Expectations and
// comparison logic stay in this parent process, outside the served directory.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync, truncateSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { randomInt } from 'node:crypto'
import { launch, open } from './browser.mjs'

const seed = Number(process.env.SEED ?? randomInt(2 ** 32))
const root = mkdtempSync(join(tmpdir(), 'zari-browser-'))
const inputs = join(root, 'cases')
const file = (name) => join(inputs, name)
const json = (name) => JSON.parse(readFileSync(name, 'utf8'))
const vectors = json('../tests/vectors/visible/reader.json')
const samples = readdirSync('dist/assets')
  .filter((f) => f.endsWith('.png'))
  .map((f) => readFileSync('dist/assets/' + f))
const results = []

async function download(page, ext) {
  const event = page.waitForEvent('download')
  await page.locator('#' + ext).click()
  const saved = await event
  assert.match(
    saved.suggestedFilename(),
    /^zarisql-(manufacturing|surat_weather)-\d+(-incomplete)?\.(csv|json)$/,
  )
  return readFileSync(await saved.path(), 'utf8')
}

async function complete(page) {
  await page.locator('#result:visible, #error:visible').waitFor()
  assert.equal(await page.locator('#error').textContent(), '')
  await page.waitForFunction(() => document.querySelector('tbody tr'))
}

function compareVectors(report, key) {
  const v = vectors[key]
  assert.equal(report.header.year, v.year)
  assert.deepEqual(report.controls.month['1'], v.january)
  assert.equal(report.tiles.filter((t) => t.state === 'padding').length, v.padding)
  assert.deepEqual(report.borders[0], vectors.month1)
  assert.deepEqual(report.borders.at(-1), vectors.day31)
  assert.deepEqual(report.tiles[31].tips, vectors.february1.tips)
  assert.deepEqual(report.tiles[31].center, vectors.february1.center)
  assert.deepEqual(report.tiles[60].center, vectors.february30.center)
  assert.equal(report.tiles[60].state, vectors.february30.state)
  v.february.forEach(({ codes, values }, i) => {
    const tile = report.tiles[31 + i]
    assert.deepEqual(tile.codes, codes)
    assert.deepEqual(report.rows[tile.date], values)
  })
}

async function inspect(page, key) {
  // Sort by the first measurement, then select by date, independent of order.
  const heading = page.locator('thead th').nth(1)
  const button = heading.locator('button')
  await button.press('Enter')
  assert.equal(await heading.getAttribute('aria-sort'), 'ascending')
  const first = Number(await page.locator('tbody td').first().innerText())
  await button.press('Enter')
  assert.equal(await heading.getAttribute('aria-sort'), 'descending')
  assert.ok(Number(await page.locator('tbody td').first().innerText()) > first)
  if (key === 'damage') {
    assert.match(await page.locator('#checks').innerText(), /Incomplete.*4 rows withheld/)
    assert.equal(await page.locator('#issues li').count(), 8)
    await page.getByRole('button', { name: 'Mar 3', exact: true }).press('Enter')
    assert.match(await page.locator('#reading').innerText(), /Erased day/)
    assert.ok(await page.locator('#petals').isHidden())
  } else {
    await page.getByRole('button', { name: 'Feb 3', exact: true }).press('Enter')
    if (vectors[key]) assert.match(await page.locator('#reading').innerText(), /Source null[\s\S]*4095/)
    await page.getByRole('button', { name: 'Feb 1', exact: true }).press('Enter')
    await page.locator('#petals button').nth(1).press('Enter')
    await page.locator('[data-zoom="4"]').press('Enter')
    assert.match(await page.locator('#reading').textContent(), /East.*[01]{12}.*\(241, 384\)/)
    const sizes = await page
      .locator('canvas')
      .evaluate((c) => [c.width, c.height, c.offsetWidth, c.offsetHeight])
    assert.deepEqual(sizes, [128, 128, 512, 512])
    await page.locator('#nextDay').press('Enter')
    assert.match(await page.locator('#date').textContent(), /^Feb 2,/)
  }
}

async function compare(browser, key, name) {
  const png = readFileSync(file(name))
  assert.ok(samples.every((sample) => !png.equals(sample)))
  const { page, context, requests, errors } = await open(browser, { width: key === 'limits' ? 390 : 1360 })
  const chooser = page.waitForEvent('filechooser')
  await page.locator('#pick').press('Enter')
  await (await chooser).setFiles(file(name))
  await complete(page)
  const tile = await page.locator('canvas').evaluate((c) => {
    const bytes = c.getContext('2d').getImageData(0, 0, 128, 128).data
    return btoa(String.fromCharCode(...bytes))
  })
  await inspect(page, key)
  const output = JSON.parse(await download(page, 'json'))
  const csv = await download(page, 'csv')
  assert.deepEqual(requests, [])
  assert.deepEqual(errors, [])
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth))
  await context.close()

  // Read the expected calendar only after the isolated browser context has closed.
  const expected = json(file(key + '.json'))
  assert.deepEqual(Buffer.from(tile, 'base64'), readFileSync(file(key + '.rgba')))
  assert.deepEqual(Object.keys(output).sort(), Object.keys(expected).sort())
  for (const prop in expected) assert.deepEqual(output[prop], expected[prop], key + ' ' + prop)
  assert.equal(csv, readFileSync(file(key + '.csv'), 'utf8'))
  if (vectors[key]) compareVectors(output, key)
  const values = Object.values(output.rows).flat()
  const pairs = Object.values(output.controls)
    .flatMap((axis) => Object.values(axis))
    .flat()
  results.push({
    case: key,
    year: output.header.year,
    layout: output.header.version,
    dates: Object.keys(output.evidence).length,
    verified: Object.keys(output.rows).length,
    fields: values.length,
    nulls: values.filter((v) => v === null).length,
    pairs: pairs.length,
    issues: output.issues.length,
    mismatches: 0,
  })
  console.log('Matched JSON, grids, evidence and CSV', key)
}

async function clear(page) {
  await page.locator('#clear').press('Enter')
  assert.equal(await page.locator('#result').innerHTML(), '')
  assert.equal(await page.locator('#file').inputValue(), '')
  assert.equal(await page.locator('canvas, tbody, #csv, #json').count(), 0)
}

async function interactions(browser, index) {
  const { page, context, requests, errors } = await open(browser)
  const input = page.locator('#file')
  await page.locator('#guide').press('Enter')
  assert.ok(await page.locator('dialog').isVisible())
  await page.keyboard.press('Escape')
  // A synthetic drop event supplies just a File, without a filesystem path.
  const data = await page.evaluateHandle(
    (bytes) => {
      const transfer = new DataTransfer()
      const binary = Uint8Array.from(atob(bytes), (c) => c.charCodeAt(0))
      transfer.items.add(new File([binary], '<img onerror=alert(1)>.png', { type: 'image/png' }))
      return transfer
    },
    readFileSync(file(index.weather)).toString('base64'),
  )
  await page.locator('#drop').dispatchEvent('drop', { dataTransfer: data })
  await complete(page)
  assert.match(await page.locator('#result h1').innerText(), /Surat weather.*2072/)
  assert.equal(await page.locator('img').count(), 0)
  const chooser = page.waitForEvent('filechooser')
  await page.locator('#replace').press('Enter')
  await (await chooser).setFiles(file(index.factory))
  await complete(page)
  assert.match(await page.locator('#units').innerText(), /minutes/)
  assert.doesNotMatch(await page.locator('#result').innerText(), /°C|Surat|2072/)
  await clear(page)
  // Cancel in the same task to exercise cancellation even on very fast hosts.
  await page.evaluate((transfer) => {
    document.dispatchEvent(new DragEvent('drop', { dataTransfer: transfer }))
    if (document.querySelector('#busy').hidden) throw Error('worker did not start')
    document.querySelector('#cancel').click()
  }, data)
  assert.equal(await page.locator('#result').innerHTML(), '')
  await page.evaluate((transfer) => {
    document.dispatchEvent(new DragEvent('drop', { dataTransfer: transfer }))
    document.dispatchEvent(new DragEvent('drop', { dataTransfer: transfer }))
  }, data)
  await complete(page)
  await data.dispose()
  const wrong = [
    'version',
    'profile',
    'mode',
    'target',
    'compass',
    'marker',
    'padding',
    'turn90',
    'turn180',
  ]
  const bytes = readFileSync(file(index.weather))
  writeFileSync(file('large.png'), bytes)
  truncateSync(file('large.png'), 32 * 1024 * 1024 + 1)
  const failures = [
    ...wrong.map((n) => file(n + '.png')),
    { name: 'cut.png', mimeType: 'image/png', buffer: bytes.subarray(0, 1500) },
    { name: 'text.png', mimeType: 'image/png', buffer: Buffer.from('<script>alert(1)</script>') },
    file('large.png'),
  ]
  for (const [i, invalid] of failures.entries()) {
    if (i) {
      await input.setInputFiles(file(i % 2 ? index.factory : index.weather))
      await complete(page)
    }
    await input.setInputFiles(invalid)
    await page.locator('#error').waitFor()
    const error = await page.locator('#error').textContent()
    assert.ok(error.length > 5)
    if (i === failures.length - 1) assert.match(error, /32 MiB/)
    assert.equal(await page.locator('#result').innerHTML(), '')
    assert.equal(await page.locator('canvas,tbody,#csv,#json').count(), 0)
    assert.doesNotMatch(await page.locator('body').innerText(), /°C|Downtime|2072|2099|<script>/)
  }
  assert.deepEqual(requests, [])
  assert.deepEqual(errors, [])
  assert.equal(page.workers().length, 0)
  await context.close()
  return failures.length
}

async function onDemand(browser) {
  const { page, context, requests, errors } = await open(browser, { samples: true })
  for (const id of ['surat', 'factory']) {
    await page.locator('#' + id).press('Enter')
    await complete(page)
    assert.equal(requests.length, 1)
    assert.match(requests.pop(), id === 'surat' ? /surat-2025-.*\.png$/ : /plant-a-2025-.*\.png$/)
    if (id === 'surat')
      assert.match(await page.locator('#credit').innerText(), /Open-Meteo.*ECMWF.*CC BY 4.0/)
    else assert.doesNotMatch(await page.locator('#result').innerText(), /Open-Meteo|°C/)
    await clear(page)
  }
  assert.deepEqual(errors, [])
  await context.close()
}

let browser
try {
  console.log('Cross-language seed', seed)
  execFileSync(
    process.env.PYTHON ?? 'python',
    ['-B', '-m', 'tools.phase03', '--out', inputs, '--seed', String(seed)],
    { cwd: '..', stdio: 'inherit' },
  )
  const index = json(file('index.json'))
  assert.equal(Object.keys(index).length, 6)
  assert.equal(samples.length, 2)
  browser = await launch()
  for (const [key, name] of Object.entries(index)) await compare(browser, key, name)
  const rejected = await interactions(browser, index)
  await onDemand(browser)
  const report = {
    seed,
    node: process.version,
    chromium: browser.version(),
    panels: results,
    freshContexts: results.length,
    nativeTileBytesCompared: results.length * 128 * 128 * 4,
    rejected,
    requestsAfterBootForLocalFiles: 0,
    samplesOnRequest: 2,
  }
  console.log(JSON.stringify(report, null, 2))
} finally {
  await browser?.close()
  rmSync(root, { recursive: true, force: true })
}
