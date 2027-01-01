// After building web/, pass the disposable --out directory from tools.phase04.
import { launch, open } from './browser.mjs'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { readPNG } from '../src/png.ts'

const folder = process.argv[2]
const file = (name) => join(folder, name)
const browser = await launch()
async function download(page, id) {
  const event = page.waitForEvent('download')
  await page.locator('#' + id).press('Enter')
  return readFileSync(await (await event).path())
}
const proof = async (page) => JSON.parse(await download(page, 'proof'))
const text = (page, id) => page.locator('#' + id).innerText()
async function action(page, id) {
  const change = page.waitForEvent('worker')
  await page.locator('#' + id).press('Enter')
  await change
  await page.locator('#outcome').waitFor()
}
async function inspect(name, png, expected) {
  const { page, context, requests, errors } = await open(browser)
  await page.locator('#file').setInputFiles(png)
  await page.locator('#outcome').waitFor()
  const result = await proof(page)
  if (name === 'limits-reinforced-chain') {
    assert.deepEqual(result.weighted['3'][0], [2030624, 496])
    assert.match(await text(page, 'values'), /recovered source null.*recovered 0/)
    await page.locator('#target').fill('2025-12-31')
    assert.match(await text(page, 'values'), /direct source null/)
  }
  await context.close()
  assert.deepEqual(errors, [])
  assert.deepEqual(requests, [])
  assert.deepEqual(result.fields, expected ?? JSON.parse(readFileSync(file(name + '.json'))), name)
  console.log('Matched all findings and traces', name)
}
async function exercise(mode) {
  const { page, context, requests, errors } = await open(browser, {
    samples: true,
    width: mode === 'basic' ? 390 : 1280,
  })
  await action(page, mode)
  assert.match(await text(page, 'date'), /Jul 10, 2025/)
  assert.equal(requests.length, 1)
  assert.ok(requests[0].endsWith('/lab/' + mode + '.png'))
  await context.setOffline(true)
  assert.ok(await page.evaluate(() => document.body.scrollWidth <= innerWidth))
  await action(page, 'four')
  const result = await proof(page)
  const name = 'a-' + mode + '-four'
  assert.deepEqual(result.fields, JSON.parse(readFileSync(file(name + '.json'))))
  const buffer = await download(page, 'png')
  const [saved, expected] = await Promise.all(
    [buffer, readFileSync(file(name + '.png'))].map((b) => readPNG(new Blob([b]))),
  )
  assert.ok(Buffer.from(saved.buffer).equals(Buffer.from(expected.buffer)))
  if (mode === 'basic') {
    assert.match(result.ambiguity, /Ambiguous.*34/)
    assert.match(result.aggregate, /Exact sum/)
    await action(page, 'breakDay')
    assert.match(await text(page, 'aggregate'), /Exact sum/)
    await action(page, 'breakMonth')
    assert.match(await text(page, 'aggregate'), /Unknown/)
    await action(page, 'resetLab')
    assert.match(await text(page, 'outcome'), /1460 direct/)
    await action(page, 'replay')
    assert.match(await text(page, 'aggregate'), /Unknown/)
    await action(page, 'resetLab')
    await page.locator('#target').fill('2025-07-10')
    await action(page, 'month')
    const july = await proof(page)
    assert.match(await text(page, 'outcome'), /124 recovered/)
    assert.deepEqual(july.fields, JSON.parse(readFileSync(file('a-basic-july.json'))))
    assert.equal(july.support[0].find((s) => s.point[1] === 10).from[0].records.length, 11)
    await action(page, 'breakDay')
    assert.match(await text(page, 'outcome'), /124 recovered/)
    await action(page, 'resetLab')
    await action(page, 'one')
    assert.match(await text(page, 'outcome'), /4 recovered/)
    await action(page, 'resetLab')
    await action(page, 'flip')
    assert.match(await text(page, 'outcome'), /4 unresolved/)
    assert.equal((await proof(page)).issues[0].code, 'bad_check')
    await action(page, 'resetLab')
    await page.locator('#seed').fill('731004')
    await action(page, 'random')
    const random = await proof(page)
    assert.equal(random.issues.length, 12)
    await action(page, 'resetLab')
    await action(page, 'random')
    assert.deepEqual((await proof(page)).fields, random.fields)
  } else {
    assert.equal(result.ambiguity, '')
    assert.match(await text(page, 'outcome'), /16 recovered/)
    await action(page, 'breakW')
    assert.match(await text(page, 'outcome'), /16 recovered/)
    await page.locator('#target').fill('2025-07-10')
    await action(page, 'breakW')
    assert.match(await text(page, 'outcome'), /16 unresolved/)
  }
  assert.equal(requests.length, 1)
  assert.deepEqual(errors, [])
  await context.close()
  await inspect(
    name + ' clean re-import',
    { name: 'copy.png', mimeType: 'image/png', buffer },
    result.fields,
  )
}
try {
  for (const mode of ['basic', 'reinforced']) await exercise(mode)
  const cases = readdirSync(folder).filter((s) => s.endsWith('.png'))
  assert.equal(cases.length, 14)
  for (const name of cases) await inspect(name.slice(0, -4), file(name))
  console.log('Offline lab passed', browser.version())
} finally {
  await browser.close()
}
